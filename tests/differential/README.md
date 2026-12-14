# Windows whole-executable fixtures

These C11 and C++20 console programs provide Windows x64 inputs for whole-executable reference runs. Each manifest records a single invocation and its expected output. The programs build independently of Forge.

The conventional C startup group compares entire native ARM64 executables with their Windows observations. Its guide records the default MinGW-w64 startup, import and TLS inventory, fixture invocations and exact stream bytes. [Conventional C startup fixtures](fixtures/startup/README.md)

| Fixture | What the invocation exercises |
| --- | --- |
| `arithmetic/add_i64` | Two signed 64-bit sums, one positive and one negative, computed by the exported two-argument leaf. Enabled for function-level differential testing. |
| `arithmetic/basic` | Two digits supply bounded signed operands, a nonzero divisor, and the shift count for a 32-bit unsigned rotation. |
| `arithmetic/weighted_pair_i64` | A signed 64-bit branch selects addition or subtraction after tripling the left operand’s low 32 bits. Enabled for function-level differential testing. |
| Integer flag fixtures | The `flag_*` leaves expose byte and word arithmetic through SETO and LAHF. `carry_chain`, `neg_flags`, `multiply_flags` and `joined_flags` exercise preservation, signed minimum, overflow and forward joins. |
| Width and condition fixtures | `integer_mix` is compiled unsigned C arithmetic. `mixed_widths`, `extensions`, `logic_flags`, `predicates` and `conditional_moves` exercise register aliases, flag results and all sixteen conditions. The extensions leaf combines a signed word and an independently zero-extended byte. In the predicates leaf, left operands 23 and 24 select the minimum and maximum signed 64-bit values. Comparing them with 1 and −1 exercises signed predicates with OF set in both directions. |
| Shift fixtures | `shift_one`, `shift_flags` and `shift_widths` exercise single-bit overflow, masked-zero preservation, narrow operands and large CL counts. `shift_dword` returns the 32-bit SHR result and CF/PF/ZF/SF for CL counts around the five-bit mask boundary. |
| Bounded jump tables | `control_flow/switch` uses a seven-case MinGW C switch with distinct operations and function-local optimization. The builder checks the linked unsigned guard, signed indexed load, base addition and indirect register jump in Debug and Release. `control_flow/jump_table` fixes the assembly shape and exercises duplicate entries, a loop back to the guard, shared and independent returns. Both manifests cover every index and out-of-range inputs. |
| Control-flow leaves | `diamond` merges different byte writes. `counted_sum` and `shift_loop` expose the iteration count or accumulator. `nested_exits` uses bits 0–2 and 3–5 of its left operand as outer and inner bounds. Its accumulator records both loops. The low two result bits identify normal completion (0), an inner early return (1), or an outer early return (2). A negative right operand returns −7 before either loop. `flag_join` consumes carry from different predecessors. `carry_loop` feeds ADC with the previous iteration’s carry. `jcc` encodes all sixteen branch decisions as distinct output bits after the same byte comparison. All seven run in both PE configurations through the decimal-pairs harness. |
| CFG edge and register regressions | `entry_backedge` adds one to its seed on each of one to eight visits to the first instruction. `identical_successors` returns ZF and CF after a CL shift and a branch to its fallthrough. `partial_join` returns a word formed by SETcc and LAHF on one path or preserved across TEST on the other. `prefixed_nop` executes LLVM's ten-byte `66 2E 0F 1F` padding NOP on every path. RAX is undefined at the first NOP and later holds a non-canonical decorative address. Its upper bits, CMP's flags and full-length fallthroughs must survive. `multibyte_nop` executes every [admitted `0F 1F /0` spelling](../../docs/lifting.md#multibyte-nop-admission) with decorative operands built from undefined RBX, R11 and R12, an absolute address, a far RIP-relative address and the live result. CMP's flags must cross six NOPs to JL. All five use the decimal-pairs harness in Debug and Release. |
| `control_flow/branches` | One pass covers the early return, even and odd digits, three switch arms, and the default. Each input byte has its own output line. |
| Stack fixtures | Six `memory/` leaves cover independent quadwords, signed and unsigned narrow loads, overlapping unaligned accesses, scaled RBP/RSP addresses, conditional stores with live flags, and loop-carried memory. Each selected leaf uses the caller-provided shadow space. The indexed leaf selects one of four adjacent doublewords initialized at fixed offsets and returns it through EAX. The indexed export saves and restores its caller’s RBP. The Windows driver calls that export directly. |
| Image data fixtures | `image/lookup` multiplies one of eight PE doublewords by the second argument. `direct` loads a high-bit constant, `spill` reloads a branch-selected pointer from the stack, and `loop` reads a bounded word array. The assembly `widths` leaf reads an executable literal pool using backward RIP references and a computed address. Debug and Release linked-export checks inspect reachable instructions and their target sections before Wine capture. |
| `image/target_join` | Two paths select addresses in different immutable sections. Self-XOR, self-SUB and wrapping 32-bit arithmetic supply the offset applied to the selected pointer before its spill, reload and final read. Separate 33 MiB read-only and 257 MiB writable virtual sections make an unnecessarily broad mapping fail during lifting. |
| `frames/calculate` | A C++ export homes the two arguments, writes a three-element volatile array, and returns its product plus sum. The Windows driver and native `calculate_pairs` harness validate every operand against the inclusive ±1,000,000,000 bounds before printing. Invalid input exits 2 with empty output. Release stores and reloads all three RSP-relative array slots before returning the result. |
| `frames/branch_locals` | A C export uses byte, signed word, and doubleword locals. Three Debug paths converge on one RBP epilogue. Release uses extending loads from its byte, word and doubleword locals and has two reachable returns. |
| `frames/count_locals` | A C export adds the loop index to a stack accumulator over zero to seven iterations. The linked loop loads and stores the same quadword at an RBP-relative slot in Debug and an RSP-relative slot in Release. |
| `functions/calls`, `functions/recursive` | The original single-depth console observation and the exported decimal-pairs entry use the same C bodies. The selected entry calls `descend`, which calls itself and passes six unsigned arguments to `combine`. Cases include depth zero, several active frames and an unsigned return of 4294967295. |
| `functions/mutual` | The two C helpers call each other. Bounded input depths reach both base cases and exercise arithmetic after each return. |
| `functions/sequence` | A C++ entry and a two-call helper update the same static counter through `increment`. The entry calls it inside a loop, conditionally repeats the pair and reads the counter directly. The pair helper reads its second increment through a pointer to a live caller stack local. The Windows driver and native harness run the ordered pairs in one process. |
| `functions/indirect_calls` | A shared helper preserves carry across direct and register calls. A RIP-relative register call reaches an inferred leaf that updates caller stack memory and a persistent counter. A recorded helper calls itself through a register. The fixture checks repeated inputs and both carry paths. |
| `functions/leaves` | An unwind-backed assembly caller calls its arithmetic leaf twice, takes both returns of a conditional leaf, runs a counted loop, and observes a store through a pointer to its frame. All four helpers omit unwind records. |
| `functions/flags` | An assembly helper saves RBX, consumes its caller’s carry with ADC and returns the outgoing carry to SETB. A second helper reads its guest return slot and subtracts the address of the instruction following its call. For left operands 100 and 101, two distinct callers enter the same leaf with flags from CMP or TEST. The leaf preserves flags when SF is set and otherwise compares DL with itself. After two returns, the CMP path reads LAHF and the TEST path reads ZF. |
| `functions/continuations` | Nine call sites encode distinct immediates in their next instruction. A shared callee reads those bytes through its saved return address. Another callee returns its continuation in RAX for the caller to spill, reload, and dereference. |
| `memory/arrays` | Stack struct fields supply products written through a pointer into a heap allocation. The program sums the products and frees the allocation. |
| Stateful globals | `globals/counters` follows branch-selected updates to initialized and zero-initialized globals. `static_lookup` accumulates immutable table entries into a C++ static local. `array` updates one byte, then observes the entire indexed word. `pointer` reloads a relocated data pointer through the stack and observes updates through both aliases. `rmw` exercises overlapping ADD, SUB, INC and DEC and exposes their flags. The Windows and native decimal-pair drivers reuse one module for the ordered input sequence. |
| `globals/retarget` | A writable pointer initialized by a `DIR64` relocation switches between two writable sections. An interior word update changes the quadword returned through its base alias. Later calls reuse both the pointer and the stored bytes. |
| `globals/state` | An initialized global, a zero-initialized global, and a static local change across iterations. Input bytes select weights from read-only data. |
| `imports/kernel32` | Process and module validity and a last-error round trip yield three Boolean results. |
| `cpp/lifetime` | The input selects both derived types. The program prints the result of virtual dispatch and the order of construction and destruction after each scope ends. |
| `runner/stderr_only` | Writes exactly `runner-error\n` to stderr and exits zero. |
| `runner/exit_nonzero` | Exits 7 with both streams empty. |
| `runner/exit_and_stderr` | Writes the same 13 stderr bytes and calls `ExitProcess(0x1234)`. |

### Last-error imports

`imports/last_error` builds an assembly export and nested helpers. The fixture build checks the linked functions’ CALL encodings and resolves their displacements against the ordinary KERNEL32 import table. The Windows driver parses all inputs, invokes the export repeatedly, then prints the decimal results. A set/read operation and a subsequent read-only operation exercise state persistence across entries without intervening CRT calls. Mode 2 saves a caller continuation outside shadow space and reads its first instruction byte after a nested getter. A late invalid decimal operand yields exit 2 and empty output on both platforms.

The `runtime_pairs` harness selects `--runtime` and links the generated ARM64 object with `forge_runtime`. The native regression suite separately interleaves two tokens in one runtime and a token in a second runtime and checks isolated failure signals for both services. Wine supplies the Windows observations. Native execution uses only the linked host, generated code and native runtime. [Link and run locally](../../runtime/README.md#link-a-lifted-windows-function)

### Pointer-taking string import

`imports/lstrlen` uses actual RIP-relative IAT calls to `KERNEL32.dll!lstrlenA` in an assembly export and nested helper, with the linked calls checked during both PE builds. Its Windows driver covers null and empty inputs, short and multi-chunk read-only literals, a writable string extended before the call, a stack string, two calls observing changed contents, and bounded pointer alternatives. Non-null cases check last-error preservation; every result executes translated arithmetic after the imported return. Literals are reachable only through service arguments.

The pinned Wine 8 reference returns zero for NULL but changes last error to `ERROR_INVALID_PARAMETER` (87). A separate reference probe records this observation. The differential NULL case compares the documented zero result and continuation only, while native runtime tests require Forge's specified last-error preservation even for NULL. This is an explicit reference-backend difference, not a Windows last-error guarantee or a reason to adopt Wine's side effect.

The case uses `runtime_pairs` with the optional Boolean `checked_memory` setting. This setting is valid only for that runtime harness and defaults to false, preserving existing scalar-service cases. Native comparisons run both baseline and `default<O2>` for Debug and Release PEs. The native regression suite additionally rebases each PE and compares both variants to the validated Wine observations. `guest_lstrlen` covers SDK-free rebasing, provenance/mapping diagnostics, and a terminal stack-read fault before a subsequent service marker; it does not equate a host trap with Windows exception dispatch. Runtime contract tests cover segmented/chunk boundaries, permissions, invalid associations, unchanged outputs and the temporary 1 MiB service limit.

The native CTest suite `guest_service_abi` also lifts Windows PE calls with one through six arguments. Its private DLL bindings supply deterministic adapters, including a five-argument buffer transfer. Baseline and O2 executables check guest results, writes and traps against explicit expectations. These fixtures run in the native gate. The Wine comparison matrix uses the production last-error and string imports. [ABI fixture](../fixtures/service-abi.s) · [Native expectations](../integration/test_service_abi.py)

## Build and inspect

From the repository root, use Docker with Linux amd64 container support. Apple Silicon uses Docker Desktop's amd64 emulation. Explicit image preparation needs access to the Debian image registry and package snapshot. Fixture compilation and inspection run with networking disabled. Rerun image preparation when a pinned image input changes. The native Forge dependency setup is independent.

```sh
make provision-fixtures
./tools/build-windows-fixtures.sh --all
./tools/build-windows-fixtures.sh --config debug
./tools/build-windows-fixtures.sh --config release
```

The wrapper configures the standalone fixture CMake project with Ninja and the Windows x64 toolchain. Each selected configuration builds twice in clean directories. The wrapper checks the exact set of executables, compares the bytes, and uses MinGW objdump to check PE32+, AMD64, executable characteristics, the zero timestamp, and the kernel32 case's four named imports. It then replaces that configuration's export directory. Each directory contains the executables and a filename-sorted `SHA256SUMS` file.

```sh
(cd build/fixtures/windows-x64/debug && shasum -a 256 -c SHA256SUMS)
build/dev/forge inspect build/fixtures/windows-x64/release/imports_kernel32.exe --format json
```

The Dockerfile pins the amd64 Debian Bookworm image by digest and installs packages from the signed 2025-02-24 snapshot. The cross compiler uses the Win32 threading model. The exact package revisions are GCC/G++ `12.2.0-14+25.2`, MinGW-w64 headers and libraries `10.0.0-3`, binutils `2.40-2+10.4`, CMake `3.25.1-1`, and Ninja `1.11.1-2~deb12u1`. The build fixes the locale, timezone, source and debug directory mappings, and PE timestamp. Debug uses `-O0 -g` and Release uses `-O2`. Compiler support libraries are linked statically. [Toolchain definition](toolchain/Dockerfile) · [Compiler and linker flags](fixtures/CMakeLists.txt)

## Manifest v1

Each UTF-8 JSON file under `manifests/` declares one executable. For example:

```json
{
  "schema_version": 1,
  "id": "memory/arrays",
  "description": "Sum weighted bytes copied from stack records to a heap array.",
  "source": "fixtures/memory/arrays.c",
  "binary": "memory_arrays.exe",
  "args": ["Forge"],
  "expected": {"exit_code": 0, "stdout": "sum=1551\n", "stderr": ""}
}
```

Use a unique lowercase `category/name` ID and a portable, case-insensitively unique `.exe` basename. Source paths are relative to this guide's directory and must resolve inside `fixtures/`. Binary names resolve inside the selected configuration's export directory. The ordered `args` list excludes the executable name. Use `[]` for an invocation without arguments.

Both expected streams are required, including empty strings. Their UTF-8 encoding specifies the exact bytes and ordering within each stream. Fixtures that request binary mode preserve LF in redirected Windows output. The conventional `puts` fixture uses default text mode and expects CRLF. The exit code is an unsigned 32-bit process status. The contract preserves whitespace and trailing newlines and uses literal strings throughout.

## Add a fixture

1. Add a small source under `fixtures/<category>/`. For binary stdio output, include `streams.h` and call `open_binary_streams()` before output. Make the result depend on arguments or an observable API operation. Bound arithmetic, shifts, memory accesses, and recursion for every accepted input. Convert environment-dependent values into deterministic checks inside the program.
2. Add the manifest under `manifests/` or a category subdirectory. Derive the expected exit status and streams from the declared input. CMake discovers targets from the validated manifests.
3. Run `python3 -B tests/differential/manifests.py`, `make format-check`, and the Docker build from the repository root. Inspect optimized code when a particular call, memory access, or branch is essential to the case. Commit source and metadata. Git ignores the generated binaries and checksums under `build/`.

## Capture Wine references

Use Python 3.9 or newer and a local Docker engine with Linux amd64 support. Run these commands from the repository root after building the corresponding configurations.

```sh
./tools/run-windows-references.sh --all
./tools/run-windows-references.sh --config release
./tools/run-windows-references.sh --fixture runner/exit_and_stderr --config debug
```

The runner locks the publication directory, withdraws the selected previous results, and loads the same validated catalog as the builder. For each invocation it checks a private binary snapshot against the export's `SHA256SUMS` and mounts that file read-only in a fresh container. MinGW objdump checks the snapshot's PE format. The container runs as an unprivileged user with a fixed hostname, UTC, `C.UTF-8`, a private initialized 64-bit Wine prefix, and networking disabled. The Windows working directory is `C:\work`, stdin reads from `NUL`, and the fixture starts with the ordered manifest arguments. Container removal discards the working directory, registry, and remaining processes.

The reference image extends the pinned toolchain with Debian Wine and libwine `8.0~repack-4`. A Windows parent starts the PE with separate inheritable pipe handles and drains both concurrently. On this Wine version the initial ntdll breakpoint follows DLL initialization. The parent detaches there, waits for termination and both pipe readers, and reads the full unsigned status with `GetExitCodeProcess`. A separate control record carries that value to the host. Wine runs with `WINEDEBUG=-all`; its launcher diagnostics have a separate channel with a bounded 64 KiB diagnostic tail.

The startup deadline is 120 seconds and the execution deadline is 10 seconds. Each fixture stream can contain up to 1 MiB. Exceeding a limit fails the invocation and the supervisor removes the container, including descendants holding a pipe open. The deadlines cover fixture execution after image preparation. The runner is intended for repository-owned console fixtures. GUI, interactive input, external services, and arbitrary untrusted programs fall outside this workflow.

### Result layout and interpretation

```text
build/differential/reference/windows-x64/wine/debug/runner/exit_and_stderr/
  result.json
  stdout.bin
  stderr.bin
```

Manifest expectations describe intended behavior. A passing reference records the observed Wine behavior for one exact binary and manifest. The publisher compares each byte with the UTF-8 encoding of the expected stream, including whitespace, CR, LF, and trailing newlines. It also checks the full exit code. Expected stderr may contain data and an expected nonzero status may pass.

The version 1 JSON names both raw files and records their lengths and SHA-256 hashes, fixture ID, configuration, pass status, exit code, binary SHA-256, relative manifest path and SHA-256, runner version, Wine version, immutable image ID, container platform, and Docker host architecture. The runner version fingerprints the host implementation and the image ID identifies the guest implementation. All three files appear together by directory rename after validation. Git ignores the output tree. A rerun of one fixture withdraws only that fixture's selected configuration.

For the combined regression, `stdout.bin` is empty, `stderr.bin` contains the 13 bytes ending in hex `0a`, and `result.json` records `4660`.

### Troubleshooting and CI

- **Missing executable or checksum mismatch.** Rebuild with `./tools/build-windows-fixtures.sh --config debug` or `--config release`. An unsupported PE fails inspection before Wine launches it.
- **Wine startup or dependency failure.** Check the fixture/configuration label, loader status, and diagnostic tail. Use the pinned toolchain's `x86_64-w64-mingw32-objdump -p` to inspect imported DLL names. A missing imported DLL can yield `0xc0000135`; a fixture that deliberately exits with that value after startup has an observable exit code.
- **Output or exit mismatch.** Rerun the individual fixture. Diagnostics identify every differing field, the first differing byte offset, both lengths, and escaped byte context. Check binary stream mode, arguments, and flushes before explicit process termination.
- **Timeout, overflow, or artifact write failure.** Check fixture termination, descendants inheriting handles, output volume, and permissions or free space under `build/differential/reference/`. Correct the cause and rerun to publish a fresh result.

The existing `windows-fixtures` job on native Linux amd64 builds both configurations, runs this CLI, reopens the entire artifact matrix, exercises real Wine failure cases, and uploads the references and matching PE exports together in `windows-x64-inputs` on success. Run `python3 -B tests/differential/reference/test_runner.py` for Wine-free tests and `python3 -B tests/differential/reference/test_wine.py` after a complete capture for integration tests. The native Forge CTest suite includes the Wine-free runner tests.

Linux amd64 CI is the canonical Wine environment. Apple Silicon results record the ARM64 Docker host separately. The image disables Rosetta AVX advertisement because the emulator can otherwise abort while restoring Wine's breakpoint signal context. On an Apple Silicon Docker Desktop host with Rosetta enabled, Wine returned AH = 0x47 for byte 0xff + 1 followed by SETO and LAHF. The defined AF bit makes the architectural result 0x57. These fixtures reject that reference during capture. Use the canonical amd64 producer or its validated artifacts if this mismatch occurs. Wine implements Windows APIs with its own loader and runtime. Equivalence with native Windows requires separate evidence and backend provenance.

## Provider-pair multi-image reference

`provider-app.exe` and `ForgeProvider.dll` are the first multi-image reference fixture. The application is fixed at the provider's preferred base, so the loader must rebase the provider. The [qualification report](../../docs/research/multi-image-reference-qualification.md) specifies the contract, the controls and the retained results. This section covers running it.

The generator links the pair and five provider controls into the fixture directory and writes `provider-pair.json`. That file holds the llvm-readobj facts the harness needs: digests, export RVAs, the relocated pointer and the import slots. The application's reported address names the generated process entry recorded in the PE header, including its `ExitProcess` wrapper. The shape oracle verifies that RIP-relative address before it can be used to derive the application base. Generation fails if the linked shape no longer matches the contract. The `provider_pair_shape` CTest checks that the oracle rejects each deliberate defect. [Sources and shape oracle](../fixtures/provider_pair.py)

In CI, `macos-dev` packages the files with the other [executable inputs](reference/executable-inputs.txt). The `provider_pair` stage of `windows-integer-reference` and of `windows-executable-reference` runs [the harness](reference/provider_pair.py) against them. For each case, the harness stages the application beside one provider renamed `ForgeProvider.dll`, runs it, and runs it again under a loader observer: Windows debug events, or Wine's `loaddll` trace. It relates the addresses within each run and compares the outcome with the [checked-in contract](reference/provider-pair.json).

Each run is classified from its own raw streams, and the receipt keeps both streams losslessly up to the 1 MiB protocol stream limit (ASCII as text, anything else as base64). A run whose stream exceeds the limit is incomplete.

- **Outcome.** A run has a confirmed outcome only when its observer reported one. On Windows that is the process exit status. On Wine it is either the fixture's exit status, which the capture parent reports only after its loader breakpoint (`exit`), or the parent's own pre-entry report, `missing Windows runtime dependency (0x…)` or `Windows loader startup failure (0x…)`, as its last line before it exits 1 without a readiness record (`loader`). Wine's debug-channel lines are set aside first. A timeout, a debugger or capture-parent failure, or status-looking text anywhere else is `incomplete`.
- **Fixture output.** Every `provider-pair/1` record is found wherever it appears, including among backend diagnostics. A marker that does not begin a complete record, or a stream that ends partway through one, is a malformed record, never absent output.
- **Requirements.** One behavioral requirement applies to each run independently, so a correct plain run never conceals the loader run, and the loader run needs no rule of its own beyond its extra observation. For each of the three behavioral cases it needs an `exit` outcome, the case's exact status, and exactly the case's fixture records in order, with nothing else: the address record, then a storage record for the positive case only. The positive case needs shared storage of sum 42 and direct read 42, and a decoy needs none. It needs the application at its fixed base, the four provider-base derivations in agreement, a provider base that differs from the preferred base and is 64 KiB aligned, disjoint image ranges, and the identity relations the case defines: the positive case keeps both, and each decoy breaks exactly one. A run's standard error must be empty, except that Wine's loader run carries the `loaddll` trace there. The loader run also needs its own reported addresses to equal the module bases that its loader records give. Addresses are never compared between runs. The requirements read each run's complete record before the contract projection drops anything, so the checked-in contract format is unchanged. The three structural controls need, in each run independently, a confirmed outcome, a status other than 0 or any status the application defines (10, 11, 12, 13, 20 and 42), and no fixture record. Diagnostics alone, such as Wine's stub report for the missing export, are allowed.

`--capture` skips only the comparison with the checked-in contract. A violated requirement, in either run, still fails, after the receipt is written as a diagnostic.

To reproduce a capture, generate the fixtures with LLVM 23.1.5 and write a checksum manifest for the eight files.

```sh
python3 -B tests/fixtures/generate.py build/provider-pair --mc "$LLVM/bin/llvm-mc" \
  --link "$LLVM/bin/lld-link" --dlltool "$LLVM/bin/llvm-dlltool" --clang "$LLVM/bin/clang" \
  --readobj "$LLVM/bin/llvm-readobj"
mkdir build/provider-pair-inputs
grep '^provider-\|^ForgeProvider' tests/differential/reference/executable-inputs.txt |
  while read -r name; do cp "build/provider-pair/$name" build/provider-pair-inputs/; done
(cd build/provider-pair-inputs && names=$(ls | LC_ALL=C sort) && shasum -a 256 $names > SHA256SUMS)
export PE_MANIFEST_SHA256=$(shasum -a 256 build/provider-pair-inputs/SHA256SUMS | cut -d' ' -f1)
```

On Windows x64 with Python 3.9 or newer, copy the input directory, set `PE_MANIFEST_SHA256` to the same digest and run `python -B tests\differential\reference\provider_pair.py build\provider-pair-inputs observations`. Under the pinned Wine image, on Linux amd64:

```sh
make provision-fixtures
image=$(python3 -B tests/differential/fixture_images.py --id reference)
install -d -m 1777 build/provider-pair-wine
docker run --init --rm --pull never --platform linux/amd64 --network none --cap-drop ALL \
  --security-opt no-new-privileges -e FORGE_WINE=/usr/lib/wine/wine64 -e PE_MANIFEST_SHA256 \
  -e FORGE_REFERENCE_IMAGE="$image" -v "$PWD/build/provider-pair-inputs:/input:ro" \
  -v "$PWD/tests/differential/reference:/suite:ro" -v "$PWD/build/provider-pair-wine:/observations" \
  --entrypoint /bin/sh "$image" -ec '/usr/lib/wine/wineserver64 -p; "$FORGE_WINE" cmd /c ver >/dev/null
    python3 -B /suite/provider_pair.py /input /observations'
```

Add `--capture` to record observations without comparing them to the checked-in contract. The fixture requirements are still checked. A capture is evidence about the exact producer bytes it names. It does not qualify Forge. `test_provider_pair.py` runs the complete harness, `--capture` path included, against a scripted Wine capture parent, and needs neither Windows nor Wine.

## Related Forge tests

The initial suite produced seven Debug and seven Release PEs with byte-identical clean rebuilds for each configuration. Native Forge inspection identified all fourteen as AMD64 PE32+ executables importing `KERNEL32.dll` and `msvcrt.dll`. On macOS, Forge reports `DLL_NOT_FOUND` for `msvcrt.dll` when inspecting without Windows DLL search paths. Release disassembly confirmed recursive calls, stack-passed arguments, stack-to-heap copies, and indirect virtual dispatch.

The SDK-free parser and lifter samples live in `tests/fixtures/`. The existing `differential` CTest uses Unicorn to compare an individual x86-64 function with the ARM64 harness.

## Compare a lifted function with Wine

On Apple Silicon, build Forge with LLVM 23 and export the LLVM selection from the [build instructions](../../docs/building.md#llvm-and-host-tools) for the harness configurations. Prepare matching Windows binaries and references with the commands above, or extract the successful Linux job’s `windows-x64-inputs` artifact into `build/`. The native comparison runs offline using those files.

```sh
make provision
make CONFIG=Debug
./tools/run-differential.sh --fixture arithmetic/add_i64 --config debug
./tools/run-differential.sh --fixture arithmetic/weighted_pair_i64 --config debug
./tools/run-differential.sh --all --config release --jobs 2
# Downloaded roots each contain debug/ and release/.
./tools/run-differential.sh --all --config debug \
  --binary-root /path/to/windows-x64-fixtures \
  --reference-root /path/to/windows-x64-wine-references
```

Use `--forge PATH` to select the executable for inspection, analysis, and lifting. Relative paths resolve from the directory where you invoke the runner. The default is the repository’s `build/dev/forge`. The report records the SHA-256 of the selected executable. To use the Xcode preset, run both commands from the repository root.

```sh
make provision PRESET=xcode
make build PRESET=xcode CONFIG=Debug
CMAKE_GENERATOR=Xcode ./tools/run-differential.sh --all --config debug --forge build/xcode/Debug/forge
```

The manifest supplies the binary, arguments and expected Windows behavior. [cases.json](cases.json) associates an enabled fixture ID with its function export, explicit ABI signature, scope and CMake harness. Each invocation snapshots the selected PE against its configuration’s `SHA256SUMS`. The consumer checks the v1 reference’s validated status, IDs, configuration, binary and manifest hashes, publisher fingerprint, and Wine provenance. It requires the designated regular stream files, verifies sizes and hashes, and independently checks the recorded bytes and full exit code against the manifest. It compares native behavior with the verified observation held in memory. A local override must point to a trusted producer’s artifacts. Hashes detect changes relative to the publication. CI obtains producer identity from its same-run artifact transfer.

For each enabled case, the runner resolves the named PE export, checks its discovered range, then lifts it once using `i64(i64,i64)`. Both the Windows driver and the ARM64 harness call their function for every manifest operand pair. The register-only C fixtures use `noipa` and function-local optimization settings. The three frame exports use the ordinary Debug and Release compiler flags. The builder checks the linked Debug RBP prologues and the reachable local operations, loop and shared branch epilogue. The count and branch locals fixtures include a 33 MiB read-only zero-fill section. Their stack reads must lift within the image budget in both frame layouts. Both native IR optimization paths execute each PE configuration. The instruction-specific cases link Windows x64 assembly with a C driver. Each such binary selects its leaf by name. The MinGW build disassembles the linked symbols and checks the expected instruction sequences before publishing the PE. For `nested_exits`, it follows reachable direct branches through the whole export, groups backedges by their dominating header, and requires an inner natural loop strictly inside an outer one. It checks for an inner continuation, separate exit decisions, and multiple reachable returns. Backward jumps to a shared return do not establish nesting.

For the call fixtures, the builder follows reachable fallthrough and branch successors within each linked function. For a register call, it checks the same-block RIP-relative LEA, matching register and linked destination. It checks each numeric CALL target against the linked helper entry and its fixture-specific unwind coverage, counts repeat sites, and requires the recursive and mutual edges in both builds. For `functions/leaves`, both builds require a unique recorded caller and zero record overlap with every reachable helper instruction. The six-argument case checks both outgoing stack slots and both callee loads. The stateful case must call its helper from inside a natural loop. The assembly checks require the nonvolatile save and restore and the comparison against the caller’s actual continuation address.

The nested-loop manifest uses `9,999,999,999` (written without separators in the arguments) as the no-exit sentinel. All operands fit the existing decimal-pairs parser. The cases include both signed 32-bit endpoints, inner and outer counts of zero, one and three, and a full seven-by-seven traversal.

Each PE configuration requires two independent native executions against its single validated Wine reference. The `baseline` build verifies the canonical IR and passes it to `llc`. The `o2` build verifies that IR, runs LLVM’s `default<O2>` pipeline, verifies the result and feeds it to the same `llc` command. The harness, code-generation options, linker settings and input pairs match. Both variants run after a successful lift, even when one fails. A fixture passes when both executions complete and both match the reference exit code and stream bytes.

The `weighted_pair_i64` export compares its original signed 64-bit inputs. It triples the left operand’s unsigned low 32 bits, then subtracts the right operand’s unsigned low 32 bits when the left input is smaller and adds them otherwise. Every intermediate fits in `int64_t`. The function disables MinGW if-conversion to exercise a forward conditional jump. Its 14 pairs include equality, both branch directions, negative results, truncation at 2³², and the decimal parser limits.

The pairs `(-1, 1)` and `(4294967295, 1)` differ only in the left operand’s upper bits and take opposite branches. Swapping the operands checks the right side independently. Wine prints `4294967298` for `(1, -1)` and `-4294967292` for `(1, 4294967295)`. The manifest expectation comes from the Wine capture. The ARM64 comparison uses the validated Windows process observations.

**Coverage is function-level.** The Windows reference exercises the entire console program. The native harness calls one lifted export with the supported two-argument signature and formats its results. Its reachable direct-call group executes in the same native module. Wine also captures the reference-only fixtures, including imports, C++ lifetime and process behavior. In particular, Windows status 4660 in `runner/exit_and_stderr` requires a future full-width guest termination channel. The current harness provides a normal zero completion. Its nonzero statuses and signals indicate execution failure.

### Reports and diagnosis

Each selected fixture has a `result.json` below `build/differential/windows-x64/<config>/<fixture-id>/`. For enabled cases, the same directory holds the PE snapshot, inspection and analysis JSON, stage logs, `generated/lifted.ll`, and separate `baseline/` and `o2/` directories containing the linked executable, compiler log, and captured `stdout.bin` and `stderr.bin`. The result records the Forge executable digest, original PE digest, reference identity, function RVA and scope, native architecture, each stage outcome, and any mismatch details. Its `variants` entries identify baseline and O2 failures independently. Each variant records its run ID, fixture ID, PE configuration and SHA-256 digests of the PE, canonical IR and actual input to `llc`. The coverage gate reopens the PE, both IR files and both sets of streams to check this evidence. Regenerate older native reports with the differential runner. The configuration’s `suite.json` records the latest selection, case report paths, and counts. A fixture counts once as executed when either native process completes, including a behavioral mismatch. Passing requires two completed comparisons matching Wine. A compilation or execution failure in the other variant still fails the fixture. Reruns replace selected artifacts under a configuration lock.

The runner requests `--diagnostics-format json` for each lift and preserves the complete stderr in `lifting.log` and stdout in `lifting.stdout`. On exit 1 it validates the version, stage, category, code and context against the request. The runner checks the reported extent, instruction location, offset, and bytes against the selected discovery row, the inspected executable section, and the PE snapshot. For a diagnostic in an inferred leaf, the runner uses the selected LLVM 23 `llvm-objdump` on that snapshot and follows local branches from the recorded caller entry. For a bounded register JMP it checks the unsigned guard and register widths, reads signed relative entries from the PE snapshot, and checks the completed graph for alternate entries. The matching `recovery_contract` test executable checks PE permissions and loader stability for the code and table spans. The runner verifies the reachable CALL and its in-range continuation. A RIP-relative import call contributes a fallthrough edge after its bytes, signed displacement and exact ordinary import slot have been checked. A guest callee must have a direct or register call site. It verifies a direct displacement or a same-block RIP-relative LEA against the linked instructions. For a forward pointer-table CALL, the runner checks the reported endpoints and pointer load against the reachable loop even when the range itself is malformed. A reported table target requires a matching guest pointer with an exact DIR64 relocation in that range. For a nested failure, the runner verifies the incoming call edge and the failing instruction independently, including when the inner function has its own forward table. Incomplete disassembly evidence fails diagnostic validation. It checks capability claims against the guest, entry restrictions, and the 64 KiB function limit. It terminates remaining members of the subprocess group before examining the output. The CLI documents the [lift diagnostic format](../../docs/diagnostics.md#function-lift-diagnostics).

In the diagnostic caller walk, `ud2` ends its path. Branch and table edges can still reach other instructions, including an alternate entry that bypasses the producing LEA. The runner verifies a rejected call prefix against the reported PE bytes and the register-call operand form. Its resolved-target checks also recognize REX2 encodings and architectural register names through R31, so an unsupported APX call retains independently checked target evidence. Production calls through unmodeled registers remain rejected; recognizing their disassembly does not enable their execution.

A validated `unsupported` diagnostic on exit 1 fails an enabled case with `unsupported_lifting_capability`. Missing or malformed records, unexpected stdout and inconsistent process status produce `lifting_failure`. A missing or ineligible discovery row produces `analysis_failure`. A Windows exit status the harness cannot represent produces `lifting_failure` before launching Forge. Success requires exit 0, empty diagnostic streams and a newly published IR file.

| Report | Where to look |
| --- | --- |
| Reference validation failure | Check the manifest, export checksum, producer identity, streams and downloaded configuration. Rebuild or recapture explicitly when the inputs change. |
| Analysis failure | Inspect `inspect.json`, `analysis.json` and their logs for missing, forwarded or ambiguous exports and conflicting ranges. |
| Unsupported instruction in an enabled case | Check the selected range and the opcode/RVA in `lifting.log`. This stage error fails the suite. |
| Lifting failure | Inspect `lifting.log` for verifier or IR publication errors. |
| Native compilation failure | The diagnostic identifies configuration, object compilation, or linking. Open the variant’s `compilation.log` for the failing command. On a full run it also points to the responsible worker’s `configuration.log`. |
| Native execution failure | Inspect the captured bytes and diagnostic for launch errors, signals, harness exit, the 10-second deadline or the 1 MiB per-stream limit. The supervisor runs with closed stdin in a fresh directory and terminates the process group on failure. |
| Behavioral failure | The report lists every differing field. For stream differences it includes both lengths, the first differing byte offset and escaped byte context. For decimal-pair stdout it also identifies the operands for the first differing expected line. Extra bytes after the last line have no associated pair. For exit-code differences it includes both semantic values. |
| Uncovered | The manifest has no enabled function-level case. Selecting only uncovered fixtures fails with zero executions. |

A full run accepts `--jobs N` (default 1). Each worker exclusively owns one fresh CMake project. With multiple workers, each build has one compiler slot. A single-fixture reproduction uses one private project for both variants. CMake configuration has a 180-second deadline, and each variant has 360 seconds for the combined object and link build. The object target marks completion after the harness, IR verification, optional optimization and object generation have succeeded. That marker identifies the failing phase even when the same build command also drives linking.

The negative suite runs serially. Ordinary behavioral and mutated-input cases borrow one configured CMake project per PE configuration and build environment. Its serial owner copies the exact test input into a short-lived build slot, clears variant outputs before each attempt, and transfers the object, optimized IR and executable into the test's own workspace. An executable becomes available after successful linking and transfer of the required intermediate files. A link failure still preserves its object, optimized IR when produced, and compiler diagnostic. The stage keeps configuration logs after disposing of temporary projects. Each observation starts a fresh process.

The CMake graph owns compiler settings, SDK selection, target architecture, sanitizer flags, the three harness objects and the runtime archive. Source, tool and product file identities protect reuse during the invocation. A changed environment or tracked input selects a fresh negative project. After a configuration failure, the next negative attempt with the same settings starts with a fresh project. A successfully configured project remains eligible for reuse after an object or link failure. A positive worker reports a changed input during its suite. The instrumented Makefiles and Xcode tests retain independent standalone projects. The multi-target link-failure regression exercises Makefiles Release and the Xcode Debug worker graph, including its generated link source.

To add coverage, capture passing Debug and Release Wine references, identify the callable export and its declared signature, then add the contract to `cases.json`. Use the decimal-pairs harness when the invocation fits. Harnesses in `tests/support/` parse inputs and format observations. The linked Forge output performs the computation.

One differential owner observes status with non-consuming waitid, checks
group membership with the leader reserved, seals signals, reaps once and
requires a separate ESRCH. A stop requests cleanup from that same waiter.
The one-second cleanup deadline includes cancellation, settlement and release.
EPERM, missing visibility and a busy group at expiry withhold results even
after exit zero. Default SIGCHLD, exclusive waiting and group-contained
children are prerequisites. Native qualification targets Darwin ARM64.
Linux membership controls require a dedicated fixture namespace.

Native suite v2, case v4, negative suite v3, startup v3 and CPU.3f experiment v5 record
`forge-differential-retirement-v3` events under each command's cleanup.
Acquisition binds the planned producer, operation, position, inputs, ordered
arguments and working directory. Reuse points to the original configuration
event. The reader reconstructs the command plan and derives the cleanup summary.
Negative scratch and reusable projects live under the differential reservation.
Both selected tests and mandatory recording take that claim before setup.
A timeout or overflow can have a null original status and a negative reap
status. Use the original revision and reader for historical generations.
Their missing facts remain unknown. Windows and Wine receipts are unchanged.

A remaining `.ctest-unsettled` reserves the differential output tree. Preserve
it and related scratch paths for investigation. Use a fresh isolated build
root after review. Do not remove markers or upload quarantined products.
Run `python3 -B tests/differential/test_retirement.py` for focused controls. Also run
`test_quarantine.py` and `test_invocation.py` in this directory.
[Compound-outcome investigation](../../docs/research/compilation-validation/build0d/compound-outcomes.md)

Use `python3 -B tests/differential/test_differential.py` for the Wine-free comparator, validator, supervisor and runner tests. With the full local artifacts available, `python3 -B tests/differential/test_native_differential.py` lifts and runs the weighted case twice in fresh directories and compares the generated IR and process observations. It checks instrumented harness linking with Unix Makefiles and Xcode. In private IR copies, it changes a return value in only one variant, truncates the right operand of the signed comparison, injects invalid IR, replaces signed word extension with zero extension, changes the indexed stack load’s stride from four bytes to one, and renames the callable wrapper to exercise mismatch, compilation, and link failures. It also sends a private baseline IR copy into a nonterminating loop, checks the native deadline and the independently passing O2 execution, and tests a failed harness invocation and a mismatched PE. The image provenance test changes one table element in a private copy of the Release PE, lifts it, removes the file, and checks the independently compiled baseline and O2 observations against the corresponding change to the Wine result. The continuation boundary tests run the same linked fixture with two additional inputs. Mode 3 reads an unmapped address derived from the continuation and mode 4 tries to overwrite its instruction bytes. The Wine probe checks for `STATUS_ACCESS_VIOLATION`, and the native probe checks for an isolated `SIGTRAP` in both variants and configurations. Isolated setter and getter bodies test runtime failures with null, zero, retired and foreign contexts. Balanced guest frames of 8, 32 and 40 bytes distinguish insufficient shadow space, misalignment and a successful call. The negative reports live under `build/differential/negative-tests/`.

### Inspecting image selection and resolver work

The native `guest_image` CTest uses synthetic PEs with 8, 64 and 512 protected relocation fields interleaved with valid `DIR64` fields. It checks unaligned reads, protected holes and relocated values with both native optimization pipelines. A private copy counts visits to the resolver's basic blocks before optimization. Baseline and O2 execute that instrumented copy for every mapped interval. The binary search visits at most `intervals.bit_length() + 4` blocks per successful lookup. A linear scan using a moving row pointer must exceed that bound. The measurement helper rejects calls that could move lookup work outside the counted body. Run the test verbosely from a built Apple Silicon checkout to print the measurements.

```sh
FORGE_IMAGE_METRICS=1 ctest --test-dir build/dev -R '^guest_image$' -V
```

For a before/after comparison, also set `FORGE_TEST_PREVIOUS_LIFT_CONTRACT` to the absolute path of a saved earlier `lift_contract` executable supporting `--emit-rebased`. An existing differential run supplies the PE snapshot and guest load base needed to measure its raw module.

```sh
case_dir=build/differential/windows-x64/release/image/spill
build/dev/tests/lift_contract --image-stats "$case_dir/image_spill.exe" 0x140000000 "$case_dir/generated/lifted.ll"
```

The JSON reports selected PE sections, full virtual backing bytes, intervals, resolver blocks and IR file bytes. `budgeted_initialized_bytes` counts the PE prefix and relocated tail fragments charged to the mapping budget. `emitted_initializer_bytes` counts explicit data in raw LLVM backing initializers and the payload written by the image constructor. A writable backing with an all-zero file prefix can have a nonzero budget charge and zero emitted payload. The native object-size check separately verifies compact zero-filled tails. `max_resolver_block_visits` gives the largest count across successful lookups. Code-generation and execution timings are observational.

## Regression CI and local reproduction

From an Apple Silicon checkout, follow the [LLVM setup](../../docs/building.md#llvm-and-host-tools) and activate the [pinned Python environment](../../docs/building.md#python-and-conan). The full gate uses Xcode, CMake 3.21+ for JUnit, and Docker with Linux amd64 images. Prepare the native configurations and fixture images before starting it.

```sh
make provision
make provision PRESET=sanitize
make provision PRESET=lint
make provision-fixtures
./tools/test-forge.sh --all
```

The stage commands also work individually. Run `--native` for formatting, clang-tidy, Debug CTest, and ASan/UBSan CTest. This stage sets `FORGE_TEST_PROVISIONING=1` and checks both JUnit reports for execution of the native executable, executable readiness, function-level native and Unicorn, guest stack, guest image, jump-table and cache-only provisioning tests. Run `./tools/test-forge.sh --executable-reference` after the dev CTest suite to check its exact PEs under pinned Wine. Local `--all` also runs this stage. The executable suite checks both byte streams and full Windows exit codes, including the marker after a fatal CRT call. For `_amsg_exit`, Wine and genuine Windows have separate recorded expectations. [Executable input list](reference/executable-inputs.txt) · [Fatal CRT reference evidence](fixtures/startup/amsg-exit/)

Run `--references` to build both PE configurations twice, inspect them, capture Wine behavior, and exercise the real capture boundaries. Run `--differential` after those stages, or after extracting the matching CI inputs. It consumes the existing exports, checks every reference, runs both configurations and the negative integrations, and writes local coverage. Preserved Wine observations from before the Conan migration can be supplied with `--reference-root` on the individual differential runner. Each observation must match the selected PE and manifest and pass the same stream and provenance checks. Use the individual fixture commands above to investigate a failure. A single-fixture run replaces that configuration’s suite index. Rerun the full differential stage to produce complete evidence.

Use the individual full-stage commands to reproduce one hosted stage locally.

```sh
FORGE_DIFF_JOBS=4 ./tools/test-forge.sh --differential-debug
FORGE_DIFF_JOBS=4 ./tools/test-forge.sh --differential-release
./tools/test-forge.sh --differential-negative
./tools/test-forge.sh --differential
```

The mandatory negative reader checks the required nested results and artifacts
against its command plan, both before publication and after download. Retained
native executables must match the variant result and the invocation that
actually acquired retirement. Retained compiler inputs include deliberately
modified variant IR alongside canonical and optimized IR. Expected compilation
and link failures have no executable. Scratch-only probes keep invocation and
retirement evidence after their products are discarded. Expected startup
rejections and pre-execution rejections retain their result records.

Debug uses Sanitize Forge. Ordinary hosted Debug uses the pinned Ninja
generator and the admitted Xcode 26.6 compiler and SDK 26.5. It sets the
same 26.5 Mach-O deployment target as the qualified Xcode harnesses. Local
Debug defaults to Xcode and accepts `FORGE_DIFF_DEBUG_GENERATOR=Ninja` when
reproducing that hosted setup with the selected SDK, deployment target,
and Debug flags. The matched host-qualification workflow uses Xcode.

With the admitted Xcode selected by `DEVELOPER_DIR`, reproduce the hosted
generator settings after provisioning the tools and inputs.

```sh
SDKROOT="$(xcrun --sdk macosx --show-sdk-path)" \
  MACOSX_DEPLOYMENT_TARGET=26.5 CXXFLAGS='-O0 -g -DDEBUG=1' \
  FORGE_DIFF_DEBUG_GENERATOR=Ninja FORGE_DIFF_JOBS=4 \
  ./tools/test-forge.sh --differential-debug
```

Hosted Release and ordinary negative tests use Dev Forge and the pinned
Ninja generator. Local Release and negative stages respect
`CMAKE_GENERATOR` and default to Unix Makefiles. The negative suite runs
once in the full command, uses Dev Forge with both contract helpers and
guest fixture configurations, and includes explicit Xcode and Unix
Makefiles probes. The full command gives all three stages one local run ID
and reconciles their reports.

PRs into `main` and pushes to `main` start runner selection, Linux quality and the Linux fixture producer independently. A validated runner selection releases presets. Dev and Sanitize become eligible after selection and the fixture job finish. A newer commit cancels the superseded run for the same PR.

| Job | Produces or verifies |
| --- | --- |
| `runners` | On Ubuntu ARM64, validates the requested labels against each role’s admitted toolchains and records the image used for Linux ownership selection. |
| `quality-linux` | Checks whole-tree formatting and runs clang-tidy for qualified Linux-owned units. |
| `macos-dev` and `macos-sanitize` | Each runs its full CTest suite with outbound networking disabled, checks the mandatory JUnit oracles, and publishes the tested Forge executable and both contract helpers with their SHA-256 digests. Dev then runs Release and the negatives. Sanitize runs Debug independently. The differential stages reuse the tested tools and provisioned LLVM on their native runners. |
| `macos-presets` | Runs macOS-owned clang-tidy, builds Release and both Xcode configurations, runs their CLI smoke tests with fixture setup, and checks the build layout. |
| `windows-fixtures` | On Linux amd64, builds each Windows configuration twice, checks PE reproducibility, captures Wine behavior and tests the capture boundaries. Publishes the exports and references together. |
| `windows-integer-reference` | On Windows Server 2022, runs the producer’s CMP16mi and prefixed-NOP PEs and the noninteractive legacy CRT application-type probes. Verifies the application-type PE hashes against the producer manifest and records the system CRT identity, exit status and stream bytes. Runs the [provider-pair composition and its controls](#provider-pair-multi-image-reference) last. |
| `legacy-windows-capture` | macOS selects CRT and VirtualQuery captures before native tests, then packages each selected PE set even after a later native test failure. Independent Windows Server 2022 steps verify the producer digests, check the x64 SDK layout and upload available observations after comparison failures. |
| `wine-query-capture` | Runs the same VirtualQuery input bundle on native Linux amd64 with pinned Wine 8. The gate requires each selected observer and its job to succeed. |
| `critical-section-windows`, `critical-section-wine` | Windows Server 2022 builds and runs the SDK lifecycle probe. Pinned Wine checks the producer's SHA-256 and runs the same PE even if the Windows comparison fails. Its capture helper records the full 32-bit guest exit code. The gate requires both observations to pass. |
| `dynamic-tls-windows`, `dynamic-tls-wine` | Windows Server 2022 builds the CRT-free SDK oracle with the MSVC and SDK versions pinned in the workflow. Both backends execute the same verified PE and compare full exit status and LastError against the Windows baseline with two explicit Wine exhaustion overrides. The gate requires both jobs. The packaged executable jobs run the focused fixture PEs on Windows and Wine. |
| `windows-executable-reference` | Verifies the complete [standalone input manifest](reference/executable-inputs.txt) and its macOS producer digest. After input and image verification, runs all five pinned Wine comparisons on Linux amd64, records each outcome, and uploads available CRT and provider-pair observations even if a comparison fails. |
| `regression-gate` | Requires each mandatory job and stage. Independently checks all three suite inventories, producer digests, IR and saved native observations against the validated Windows inputs. |

The gate requires the Wine stages `matherr_wine`, `executable_reference`, `crt_abort`, `crt_streams`, `crt_vfprintf` and `provider_pair` to succeed. It also requires the Windows math-error oracle stage `oracle`, the Windows `math_registration`, `amsg_exit` and `provider_pair` stages. The fatal CRT stage verifies the original executable probes and full error-ID sweep against the historical Windows summary and publishes only structured evidence. Retrieve `executable-reference-inputs` from the run to inspect the full PE set and its checksums.

The gate independently verifies the combined preset outcomes, macOS analysis inventory and native CTest producer receipts. The gate uses each stage's artifact ID from the producer's job outputs. Every suite records the workflow run, producing attempt, checked-out revision, Windows input artifact ID and tool digests. Each positive case and native variant must match its own configuration's run ID. The gate checks the expected suite index against the result files, reopens both IR variants and their saved streams, and requires every discovered negative test to have one passing result. Reference-only and blocked cases still require validated inputs and their expected classification.

GitHub can reuse successful jobs from earlier attempts of the same run and revision. A gate-only rerun reopens those artifacts, and a Sanitize rerun pairs fresh Debug evidence with reused Release and negative evidence. Expired evidence fails the gate and requires rerunning its producer. If fixture production fails, native verification still runs. A Release failure still allows the negative suite and reference consumers with the required inputs to run. Dev's reference consumers can start when the entire Dev job finishes.

The gate publishes a job summary and `build/differential/coverage/coverage.json`. Each row identifies its configuration, target, scope, reference and case report. Stage artifacts are named `macos-arm64-differential-<stage>-a<attempt>` and retained for seven days. Extract Debug and Release into `build/differential/windows-x64/<config>/` and negative evidence into `build/differential/negative-tests/`. The native harness in the downloaded diagnostics can be made executable with `chmod +x`. Failed Windows captures are available in `windows-diagnostics-a<attempt>`.

The same hosted gate enforces the explicitly selected qualification claims in
its `coverage_report.py` invocation using repeatable `--require-qualified FORM_ID`
arguments. It selects seven bounded ADD/MOV/SHR observation claims and six
CPU.3d sequence claims (aliases, carry/borrow, flag preservation, dynamic shift,
control-flow join and stack/internal-call dependencies).
Instruction-support PRs add their actual instruction-form IDs to that visible
workflow argument list; an observation claim cannot substitute for an instruction
claim. The owner passes its freshly validated in-memory evidence to qualification,
which also checks each ordinary case's reviewed observation contract. There is
no imported qualification-summary file and no additional native job.

Both `coverage.json` and `qualification.json` remain in `regression-coverage`
when named acceptance fails. They retain selected IDs, claim kinds, unresolved
obligations and exact failures; `ordinary_gate` distinguishes ordinary regression
success from qualification acceptance. Failed overall coverage imports no positive
ordinary qualification. Validated mismatches, stage failures, unavailable evidence
and incompatible identities remain distinct at the scope actually established.
Fixture/helper/manifest/comparison changes require a reviewed observation-contract
transition even after fresh execution matches updated expectations.
[Authoritative contract and workflow](../../docs/instruction-qualification.md#existing-hosted-evidence-producer)

The six `arithmetic/sequence_*` fixtures use the existing integer driver and
200 deterministic scalar projections per configuration. Their entire ordered
input matrices and exact streams are checked by `test_sequence_observations.py`;
linked shape checks bind the dependency, projection and call boundaries.
Their baseline/O2 native comparisons and Debug/Release Wine references remain
mandatory separate evidence. Supplemental GNU x64 mutation experiments reuse
the existing scalar harness and do not publish ordinary qualification receipts:

```sh
python3 -B tests/differential/test_sequence_observations.py
python3 -B tests/differential/test_sequence_observations.py --native-controls build/tmp/sequence-controls.json
```

The optional second command requires Linux x64 and installed GNU C++/binutils.
[CPU.3d scope, LLVM analysis, evidence and limitations](../../docs/research/cpu3d-implementation.md)
describes the actual projections and reproduction of the separate IR experiment.

| Coverage status | Evidence |
| --- | --- |
| `passed` | A completed native execution matched the validated Windows observation in all fields. |
| `failed` | A completed execution differed in stdout, stderr, or full exit status. |
| `error` | Required evidence was missing, inconsistent, or invalid, or an enabled stage failed. Inspect the stage diagnostics first. |
| `reference_only` | The PE has a validated Windows reference and no differential case enabled for this configuration. |
| `blocked` | A validated fixture has a predeclared capability limitation for this configuration. The row records the reason. |

For a new enabled case, add its function contract to `cases.json` and add a matching `id`, `config`, `target` obligation to `coverage-baseline.json` for each supported configuration. Cases default to Debug and Release. Use the optional nonempty `configs` list for a narrower contract. A known blocker may be declared as a fixture ID with `blocked_reason` and optional `configs`. A fixture can have an enabled entry for Debug and a blocked entry for Release when their configurations are disjoint. CI never converts an enabled failure into a blocker. An intentional coverage reduction requires matching definition and baseline edits plus an explanation in the PR, preferably with a replacement test or tracking issue. The baseline is maintained by hand.

### Reference-process failures and lifecycle evidence

Windows reference executables run under the [lifecycle observer](reference/lifecycle.py), not `subprocess.run`. The CRT stream, `printf`, math-error, dynamic-TLS, critical-section and provider-pair harnesses reach it through `crt_streams.launch`; the `Windows*` executable classes reach it directly. The guest starts suspended inside a Job object with `KILL_ON_JOB_CLOSE`, so its descendants are owned and cannot hold an inherited pipe after cleanup. Guest exit and end-of-file on each stream are recorded separately. A missed deadline raises `TimeoutExpired` with a phase:

| Phase | Meaning |
| --- | --- |
| `awaiting-exit` | Every captured stream reached end-of-file, but the guest had not terminated. |
| `awaiting-exit-and-eof` | Neither the guest nor at least one stream completed. |
| `awaiting-eof-after-exit` | The guest terminated, but another handle holder kept a stream open. |

Before cleanup, the observer records the exit state, every job process, each thread's state, wait reason and module-relative RIP, and the busiest host processes. Records hold stream sizes and SHA-256 digests, never bytes. Minidumps are written only when `FORGE_LIFECYCLE_DUMPS` names a directory, and never for private cases 36 and 37. `FORGE_LIFECYCLE_DIAGNOSTIC_SECONDS` keeps watching after the deadline to measure how long a stall lasts. It is unset in CI, and a late exit is still a failure. Cleanup terminates the job and bounds the drain that follows.

A lifecycle record's `cleanup.status` is `confirmed` only when two things hold. Every tracked process handle must be signalled, and a membership query after cleanup must have succeeded and found no member. Any other result is `unconfirmed`, and the failed operation or query is named: a failed termination, an unopenable member, a failed wait, a truncated job listing, or a failed `ps`. A guest that completed but left cleanup unconfirmed raises `ObserverFailure`. A timeout keeps its `TimeoutExpired` and records the same cleanup facts. On POSIX the observer owns a process group, and a descendant that calls `setsid` or `setpgid` escapes it. A failed snapshot is recorded in `diagnostic_errors` and never replaces the primary classification. A failed retention is reported on stderr. `termination` separates:
- `deadline_expired`;
- the diagnostic window's result: `late-exit`, `persisted` or `not-observed`;
- `ended_by`: `guest-before-deadline`, `guest-after-deadline`, `observer` or `unconfirmed`.

None of these names a mechanism.

Each process entry in a Windows snapshot lists its modules with their PE identity: COFF machine, `TimeDateStamp`, `SizeOfImage`, and CodeView GUID, age and PDB name. A thread's `module+0xoff` location is relative to the build with that identity. [`symbolize.py`](reference/symbolize.py) writes `symbols.json` (`forge.reference-symbols.v2`) with one status per location: `resolved`, `symbols-unavailable`, `missing-identity` (every v1 record), `identity-mismatch`, `binary-unavailable`, `unsupported-capture` or `symbolization-failed`. A heuristic stack candidate is a hint, never a resolved frame.

Each failure writes a `forge.reference-lifecycle.v2` record (v1 records remain readable) to `FORGE_LIFECYCLE_EVIDENCE` and prints a one-line summary. CI retains these records in each job's attempt-specific artifact. Windows observations use `windows-crt-stream-observations-a<attempt>` (`lifecycle/`), and the Wine stages use `wine-crt-stream-observations-a<attempt>` and `matherr-wine-a<attempt>`. The SDK oracle jobs use `matherr-reference-a<attempt>`, `dynamic-tls-*-a<attempt>` and `critical-section-*-a<attempt>`, and consumers download them by artifact ID.

The Wine capture parent publishes a `failure` record (`category=<loader|operation|capture|usage> code=0x… detail=…`) into its working directory before any nonzero exit. It writes `failure.tmp`, checks creation, every write, the flush and the close, and then renames it to `failure`. If publication fails, it prints `failure record not published: <stage> (Win32 <error>)` on stderr and keeps the category status:

| Status | Category | Meaning |
| --- | --- | --- |
| 1 | `loader` | The established loader report on stderr, which `provider_pair.py` interprets. `detail` separates `create-process` from `exit-before-loader-breakpoint`. |
| 2 | `operation` | A Win32 operation of the capture parent failed. |
| 3 | `capture` | A capture file could not be read or written. |
| 64 | `usage` | Invalid arguments. |

`crt_streams.launch` retains a `forge.wine-capture-failure.v2` record. It holds the parent's status, the readiness and exit records, the parent's `failure` record and its parsed `failure_record.state`, an `attribution`, and the stream digests. The record is `valid` only when it matches the format exactly and its category agrees with the status. Other states are `inconsistent`, `malformed`, `missing`, `incomplete-publication` (a `failure.tmp` was left) and `publication-failed` (the stderr report). `attribution` is `capture-parent` for a valid record or a reported publication failure, and `unresolved` otherwise. A missing record does not show that the failure came from below the capture parent: the parent may have died before publishing it. Attributing a failure to Wine needs independent positive evidence, such as a Wine diagnostic that names the fault. The fatal CRT observer (`amsg-exit/capture.c`) drains its child's pipes while it waits. It records the wait, termination and stream-drain results in `lifecycle.txt`, which failure retention keeps. It exits 2 for an observer failure, 3 for a child that did not terminate and 64 for invalid arguments.

**Reading a Windows stall.** A guest whose only remaining thread is `ntdll!TppWorkerThread`, idle in `ntdll!NtWaitForWorkViaWorkerFactory` (`ntdll.dll+0xa3ec4` on the current runner build), returned from its entry point while a loader worker was still alive. Returning from a raw `/entry` point exits only the main thread, so the process ends only when its last thread does. This is the confirmed cause of the recurring Windows reference timeouts. Every ordinary reference program now ends through process exit (`forge_process_entry`), which `reference_process_exit` checks. Fixtures that return from their entry on purpose are admitted only through the [entry-lifecycle manifest](reference/entry-lifecycle/manifest.json): they are built unwrapped, never join the ordinary lists, and run only in the manual [entry-lifecycle research workflow](../../.github/workflows/entry-lifecycle-research.yml). [CI.4c](../../docs/research/entry-lifecycle-semantics.md#3-fixture-admission) [Findings and remaining obligations](../../docs/research/reference-process-reliability.md#findings)

**Entry-lifecycle research runs.** A research run admits its inputs only after checking three things: GitHub's digest of the producer artifact, the producer's `identity.json`, and identical experiment sources in the research checkout (`entry_lifecycle.py admit`). It then launches exactly the manifest's plan for each arm. Observer failures, unconfirmed cleanup and incomplete guest records are distinct statuses, never lifecycle results. Imports into [`docs/research/entry-lifecycle/`](../../docs/research/entry-lifecycle/) are immutable and are re-derived at their research revision. Locally, `windows_entry_lifecycle` covers the plan, budget, identity, parser and archive mutations. `entry_lifecycle_observer` runs the unchanged observer against scripted Win32 results and injected faults, and `entry_lifecycle_evidence` validates the archive. None of these is a native observation. [Experiment integrity](../../docs/research/entry-lifecycle-semantics.md#12-experiment-integrity-ci4c1)

None of this retries, extends a deadline or relaxes a comparison. The [reproduction workflow](../../.github/workflows/reference-reliability.yml) repeats the launches on hosted runners for research only. Its driver judges each launch against the observation the repository already pins for that label ([`reliability_expectations.py`](reference/reliability_expectations.py)), and exits 2 before launching when an expectation is missing or ambiguous. [CI.4 investigation](../../docs/research/reference-process-reliability.md)

### CI timing and worker selection

Forge CI caps `macos-dev` at 55 minutes, `macos-presets` at 40, and `macos-sanitize` at 65. Within the native suite, CTest allows five minutes for `native_console` with ASan and UBSan enabled.

Each stage artifact contains `stages.tsv` with elapsed time and exit status. The differential summary also gives cumulative worker time for reference validation, analysis, lifting, configuration, the native target build, execution and comparison. It records configuration and build invocation counts and process CPU time. The negative runner prints each mandatory test duration and its suite CPU time. Cumulative times overlap when workers run concurrently. See the [CI performance audit](../../docs/research/ci-performance-audit.md#ci2-differential-execution) for the workflow timing method.

| Hosted run, 29 Windows references and 19 enabled fixtures per configuration | Elapsed through gate | macOS runner time | Differential job |
| --- | ---: | ---: | ---: |
| [Before the change](https://github.com/RecastIR/forge/actions/runs/43540234265) | 45m39s | 45m21s | 18m26s |
| [Two workers, cold Conan and compiler caches](https://github.com/RecastIR/forge/actions/runs/43545829055/attempts/1) | 18m12s | 25m40s | 5m57s |
| [Same commit, warm caches](https://github.com/RecastIR/forge/actions/runs/43545829055/attempts/2) | 18m27s | 28m33s | 9m15s |

Before the change, per-variant CMake configuration took 11m14s across 76 positive variants. The cold two-worker run included nearly five minutes waiting for the differential runner. On the warm rerun the two native builds had 27/27 compiler-cache hits, while the nine negative integrations took 3m54s versus 2m00s on the cold run. Queue time and Xcode performance both affect total latency.

CI uses four fixture workers per positive stage. In an earlier single-runner experiment on identical inputs, both full positive suites took 257s with one worker, 150s with two, and 118s with four. Including setup, all negative integrations, transfers and gate reconciliation, one four-worker runner took 4m39s from job start. Splitting the fixtures over two four-worker runners took 6m44s and consumed 9m55s of macOS runner time versus 4m25s. All comparisons produced matching fixture evidence. [Hosted worker and sharding experiment](https://github.com/RecastIR/forge/actions/runs/43548398069) · [Production measurements](https://github.com/RecastIR/forge/pull/11)

Native builds use three compilation jobs and a runner-local ThinLTO cache.
Hosted Dev, Sanitize, and preset verification use the bounded
[compiler object cache](../../docs/building.md#hosted-apple-toolchains).
In an earlier Debug trial, a fresh runner restored an 11.8 MB compiler
cache and built in 65.8s versus 90.2s cold. Editing one translation unit
caused one miss and 26 hits. The rebuilt object contained the changed
symbol. A profile edit changed the Conan key and regenerated the same
locked package identity. [Compiler-cache trial](https://github.com/RecastIR/forge/actions/runs/43546000884) · [Cold toolchain validation](https://github.com/RecastIR/forge/actions/runs/43546114845) · [Conan invalidation trial](https://github.com/RecastIR/forge/actions/runs/43547833484)

Repository administrators should require the GitHub Actions check `regression-gate` on `main`, require pull requests and code-owner review, and retain other required checks. The baseline and ownership file designate `@ziflex`. Add a second owner with write access before enforcing owner reviews on baseline changes authored by `@ziflex`. Verify the status check after the first hosted run.

## Exact immediate multiply qualification

`arithmetic/imul_immediate` forces `IMUL32rri` bytes and observes twenty explicit
boundary cases through seventeen projections each: all fifteen non-stack GPRs,
CF/OF and unchanged RSP. Undefined arithmetic flags are excluded by architecture;
the production proof tests reject their consumers. Debug and Release baseline/O2
ordinary native executions and Wine references remain mandatory. The existing
Windows integer-reference job additionally captures both exact PEs through the
existing Job-owned lifecycle launcher. The coverage owner validates raw streams,
input/producer identities and retirement before associating this native reference.
No target result or stale summary can substitute for it. See the
[A1.CPU.1 CPU-D9 record](../../docs/research/application-workloads/a1-cpu1/README.md)
for the exact instruction claim, restrictions, reviewed-transition candidates and
current missing evidence. This does not qualify zlib workload execution.

## Bounded checked workspace observations

`workspace/checked` uses the ordinary fixture build, selected-root lift, native
baseline/O2 build and process owner. `tests/support/workspace.cpp` accepts a workspace
RVA, a WSI1 input file and a lifecycle JSONL output path. WSI1 contains a four-byte
magic, little-endian record count (1–16), then unique u32 case IDs and exactly 11,184
bytes per case. All input is checked before instance creation. WSV1 retains one
ordered ASCII record per case: ID, full 64-bit return in hexadecimal, exact initialized
bytes and complete readback in hexadecimal. The separate receipt records descriptor
rows and checked-entry/copy/teardown statuses. `workspace.py` validates both artifacts
and process retirement before ordinary exact stdout/stderr comparison can pass.

Each native variant also executes address, permission, association and retirement
controls in fresh owned processes. The terminal guard control retains its signal and
confirmed process termination; it cannot count as a semantic success. The ordinary
Wine fixture captures both PE configurations. A specialization of the existing native
Windows Job observer adds independent Windows x64 capture in `windows-integer-reference`;
`regression-gate` joins it to the same PE/corpus and rejects missing or conflicting
producer/cleanup facts. No runner job, dedicated macOS campaign or instruction claim
is added. The linked assembly shape is checked during fixture construction.

`workspace.a1_inputs()` reconstructs the frozen A1 corpus through its existing owner
and checks its identity and complete payload hashes. `workspace.a1_wire()` serializes
actual accepted readback into the unchanged 11,195-byte A1V1 records, projecting the
architectural return to low 32 bits. It never computes the checksum and independently
requires preservation of the final reserved byte. This prepares the A1.2 adapter;
it does not execute or qualify zlib. See the [candidate and handoff](../../docs/research/application-workloads/a1-exec1/README.md).
