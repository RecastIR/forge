# Validation, producer identities and replay

The build and measurement records are in [build.json](evidence/build.json). [static-receipts.zip](evidence/static-receipts.zip) contains raw logs from all eight invocations, the final compile/link commands, archive and object identities, full link maps, macros and optimizer options. It contains the complete image and symbol reports for one byte-identical member of each pair. Repeat-build logs, commands and input identities remain separately attributable. Generated executables stay in disposable build output.

## Reproduce the inspections

Use the [fixture procedure](../../../../tests/differential/workloads/zlib-adler32/README.md#rebuild) and a locally provisioned Forge Dev build. Configure the opt-in research target against the same source as the CLI. The commands below assume a prepared build environment and the repository-selected LLVM tools on PATH. `tree` names one completed Windows build directory. Use its absolute path.

```sh
set -eu
research="$(pwd)/docs/research/application-workloads/a1-1"
workload="$(pwd)/tests/differential/workloads/zlib-adler32"
export BUILD_ROOT="$(pwd)/build/tmp/a1-native"
make provision PRESET=dev
make configure PRESET=dev CMAKE_ARGS="-DCMAKE_PROJECT_Forge_INCLUDE=$research/observe.cmake"
cmake --build "$BUILD_ROOT/dev" --target a1_static_observer forge
forge="$BUILD_ROOT/dev/forge"
observer="$BUILD_ROOT/dev/a1_static_observer"
cd "$tree"
pe=bin/a1_adler32.exe
"$forge" inspect "$pe" --format json >forge-inspect.json
strict=0
"$forge" inspect "$pe" --strict --format json >forge-strict.json || strict=$?
test "$strict" -eq 3  # reproduced with no configured MSVCRT DLL directory
"$forge" analyze "$pe" --functions --strict --format json >forge-functions.json
"$observer" "$pe" 0x1530 >recovery.txt
llvm-readobj --file-headers --section-headers --coff-imports --coff-exports \
  --coff-basereloc --coff-tls-directory --coff-load-config --coff-debug-directory \
  --unwind "$pe" >llvm-image.txt
llvm-objdump -d --x86-asm-syntax=intel "$pe" >llvm-disasm.txt
python3 -B "$research/inventory.py" . "$workload/corpus.json" >instructions.tsv
```

Compare the last output with the retained TSV for that configuration. GNU PE inspection in the build uses the repository's existing `build.inspect_pe`; Ninja and GNU binutils independently record the inputs, PE tables, map, symbols and assembly. The native reader uses repository LLVM 23.1.5. The workload-local Python utilities capture actual command inputs or independently verify a finite dataset. Build configuration, scheduling, process ownership and the ordinary fixture catalog stay with their existing owners.

The [static observer](observe.cpp) constructs the production validated entry and recovered group, reports each step through the existing operand classifiers, and runs `analyzeGroup` for the checked Windows two-integer entry at the preferred image base. It stops before IR construction. This establishes the production CFG and which classifier paths recognize the steps. A recognized form still needs its operand, memory, invocation and qualification obligations. A local build of the producer-tree-equivalent CLI first generated the retained reports. A fresh configure and build from the inspected main reproduced both CLI JSON reports, strict reports and both graph/classifier reports byte-for-byte. Fresh tool SHA-256 values were `a4c142f7fc3053b74e360172a930c61a3fcb92279602bfce7a4bae9b690e1315` (Forge) and `0974375b283d885b2ff7af69093bee247b257fc7e72edbeca6229efc48c16c19` (observer).

## Local results

| Check | Result |
| --- | --- |
| Git source, license and dependency closure | All five expected Git objects and SHA-256 values matched the pinned checkout byte-for-byte. Both actual upstream depfiles name the same four original source/header files. The default modulo macro path is active in both effective macro dumps. |
| Driver, ABI, corpus | Windows x64 compile-time width/layout assertions passed. Two independent checksum calculations agreed on all ten cases. Regeneration reproduced the frozen manifest; both linked 160-byte case tables matched every length, seed, schedule and byte-pattern selector. The two 11,111-byte cases both produce expected checksum 835101582. |
| Clean builds | Debug 128,017 bytes and Release 120,037 bytes. Both pairs passed raw byte comparison and both repository PE-policy inspections. Each build emitted a map and full command trace. |
| Independent PE / graph | GNU binutils, LLVM and Forge agree on the selected entry and bytes. LLVM/Forge cross-checks cover all twenty section extents and permissions, imports, exports, relocation entries, runtime-function/unwind ranges, entry and TLS addresses. Independent direct-edge traversal agrees with Forge on all 724 instruction sites and 66 blocks across the pair. No unresolved selected edge. |
| Negative static controls | On each PE separately, the inventory rejected a changed root instruction byte, a changed linked case descriptor, a missing recovered step, a substituted block successor and a changed independent import report. All ten controls failed for their intended discrepancy. |
| Capability accounting | Summed opcode/mnemonic/classifier rows equal the independent ledgers. Debug has six unrecognized forms at fourteen sites. Release has one at five sites. The ordinary and managed qualification reports have separate modes, scopes and original digests. |
| Source applicability | Actual CI.5 tested tree to inspected main differs on sixteen TOOL.0 documentation paths. Rechecked the 93 ordinary fixture manifests and the byte identity of active qualification/build dependencies. The task adds no ordinary selection or successor. |
| Tool quality | Repository format-check, explicit clang-format verification of the new C/C++ files, six fixture-manifest tests and the structural qualification validator against the exact base passed. Local cache-only `make provision PRESET=lint` and `make lint` completed with the repository's installed Conan environment and LLVM 23.1.5. Clang-tidy covered 154 translation units and retained existing warnings. An initial provisioning call without the project's virtual environment failed before configuration. The fresh Dev build and local static observer passed. |
| Execution boundary | No PE executed on Windows or Wine, no workload IR or native product was generated, and no dedicated hosted run was requested. The retained checksums are corpus expectations. Ordinary qualification history supplies owner evidence only. |

## Resource accounting and failed attempts

The four successful runs took 20.96 seconds in total, including Docker startup, configuration, the selected build and static inspections. The cgroup-v2 `memory.peak` readings were 96,342,016 / 98,840,576 bytes for Debug and 124,416,000 / 121,499,648 bytes for Release. These are whole-container peaks sampled near completion. macOS `/usr/bin/time -lp` measured elapsed time and the Docker client separately, including client RSS, user and system time. Container-wide CPU seconds were not measured. The image was already present locally.

The first Debug attempt failed at 5.07 s on the two original combine-helper sign conversions. A second attempt linked the final Debug bytes but its evidence collector treated GNU ld's synthetic `LOAD dll stuff` as a filesystem path and failed at 4.64 s. The collector now recognizes that exact linker-generated entry and hashes the other LOAD inputs. Both initial outcomes remain in the archive. The initial six invocations totaled 30.67 s. Two additional normal-entry replays mounted the published source directories read-only and ran with the host UID/GID. Both matched the original bytes. These took 9.06 and 5.22 s, with cgroup peaks of 250,413,056 and 121,896,960 bytes. Total wall time for all eight invocations was 44.95 s. See the [build record](evidence/build.json) for individual Docker-client costs and artifact identities.

[Source receipt](evidence/build-sources.sha256) covers the workload inputs, the opt-in producer files and the ordinary catalog read by fixture configuration. From the repository root use `shasum -a 256 -c docs/research/application-workloads/a1-1/evidence/build-sources.sha256`. Per-translation-unit system inputs and selected linker inputs are in the archive.
