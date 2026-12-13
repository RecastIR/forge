# Local validation and replay

[Investigation](README.md) · [Checksums](evidence/SHA256SUMS) · [Synthetic results](controls/README.md) · [Hosted proposal](hosted.md)

## Scope and recovery cost

The baseline is integrated main `c2d0bf92e0e98f3f2ac95ba9e53e7fa93e548fc6`.
The [research probe](probe.cmake) and [controls](controls/README.md)
are opt-in. Both Dev builds use identical production sources. [measure.py](../a2-rec1/measure.py) runs the unchanged
[A2.1 command observer](../a2-1/observe.cpp) with builds and tests idle.
Each row gives medians from ten fresh processes after one discarded warm-up.
The links include individual samples and extrema.

| Build and PE | Recovery wall, µs | Parent CPU, µs | Lifetime peak RSS at recovery end, bytes |
|---|---:|---:|---:|
| [Base Debug](evidence/base/Debug-cost.json) | 46,518.5 | 46,510 | 18,030,592 |
| [Base Release](evidence/base/Release-cost.json) | 15,540.5 | 15,543 | 13,615,104 |
| [Research Debug](evidence/candidate/Debug-cost.json) | 46,134.5 | 46,127.5 | 18,014,208 |
| [Research Release](evidence/candidate/Release-cost.json) | 15,477.5 | 15,477 | 13,631,488 |

The timing interval closed on failed recovery in every sample. Peak RSS
includes earlier process activity. The small differences between builds
measure variability at the same rejection boundary. There is no measurement
of a saved-pointer algorithm. An initial shell assignment to a read-only
variable interrupted collection. Both series above were collected afresh.

The [untimed traces](evidence/application.json) agree at `0x140000000`
and `0x143210000`. Register proofs visited 157 positions in 119 walks for
Debug and 24 in five walks for Release. Each maximum was 9 of 256.
The 56 and 16 deferred binding events respectively include repeats and
other import sites. Release consumed 2 positions at `0x174dd` and 1 at
`0x17901`. The CLI reproduced the [prior](../a2-rec2a/evidence/candidate)
diagnostics byte for byte. Neither main yielded a complete application graph.

## Local setup

Use Bash from the checkout root on Apple Silicon. This run used macOS
26.7.3 (25G342), Xcode 27.2 (27B52), LLVM 23.1.5 and Python 3.12.16.
Use the [provisioned environment](../a2-rec1/validation.md#input-provenance-and-replay)
with Python and LLVM on PATH, `LLVM_CONFIG`, `LLVM_DIR` and `CONAN_HOME`
set and dependencies already cached. Set the following in each checkout.
For a standalone synthetic replay only the research checkout is needed.

```bash
set -euo pipefail
export FORGE_STYLE_BASE=c2d0bf92e0e98f3f2ac95ba9e53e7fa93e548fc6
export CMAKE_BUILD_PARALLEL_LEVEL=5
N="$PWD/docs/research/application-workloads/a2-rec2b"
R="$PWD/docs/research/application-workloads/a2-rec1"
D="$PWD/build/dev"
T="$PWD/build/tmp/rec"
mkdir -p "$T/lto"
BASIC="-DCMAKE_EXE_LINKER_FLAGS=-Wl,-cache_path_lto,$T/lto -DPython3_EXECUTABLE=$(command -v python3)"
make provision PRESET=dev CACHE_ONLY=ON
make configure CMAKE_ARGS="$BASIC -DCMAKE_PROJECT_Forge_INCLUDE=$N/probe.cmake"
cmake --build "$D" --target qr_observer forge qr_trace recovery_contract lift_contract \
  a1_static_observer executable_contract lift_command forge_native_harness register_state_harness \
  checked_memory_harness forge_runtime forge_startup process_harness invalid_artifact \
  memory_operand_contract import_trace string_service_harness abi_service_harness -j5
```

The commands combine the Dev target lists for a clean replay. During the
investigation the initial Dev build used `$R/trace.cmake` at the base and
was reconfigured with [probe.cmake](probe.cmake) to add `import_trace`.
Only the separate observers link the build-directory copies. No test
registration, qualification baseline or production target changed.

Run the [standalone controls](controls/README.md) after this build. All 31
rows reproduced byte for byte. Five complete graphs gave 20 successful
ARM64 runs across two bases and two optimization levels. All four redirected
direct-import targets faulted as expected. Five existing refusal controls
reached their intended checks. The other 21 stopped at the reload-dependent
CALL, before any deeper proof of the saved value. No saved-target execution
or saved-target mismatch was possible.

## Regression checks

```bash
ctest --test-dir "$D" --output-on-failure --no-tests=error -j2 -R '^(fixtures|recovery_contract|lift_contract|lift_command|executable_contract|executable_object|executable_readiness|discovery|lift_general|lift_cyclic_state|lift_writable_code|guest_jump|guest_indirect|guest_stack|guest_imports|guest_image|guest_checked_memory|guest_service_abi|memory_operand_contract|memory_operand_observations|native_executable|windows_fixture_shape|differential_coverage|instruction_qualification|instruction_qualification_validation|instruction_qualification_evidence|workspace_observations|workspace_reference|cpp_style)$'
make provision PRESET=sanitize CACHE_ONLY=ON
make sanitize CMAKE_ARGS="$BASIC" CTEST_ARGS="-j2 -R ^(recovery_contract|lift_contract|lift_command|executable_contract|executable_readiness|guest_imports|guest_jump|guest_indirect|guest_stack|guest_checked_memory|guest_service_abi|memory_operand_contract)$"
make provision PRESET=lint CACHE_ONLY=ON
make format-check
make lint
python3 -B tests/differential/test_differential.py
python3 -B tests/differential/qualification.py --base-ref "$FORGE_STYLE_BASE" --format json --structural-only >"$T/structural.json"
python3 -B tests/differential/qualification.py --base-ref "$FORGE_STYLE_BASE" --format json >"$T/historical.json"
git diff --check "$FORGE_STYLE_BASE" HEAD
(cd "$N/evidence" && shasum -a 256 -c SHA256SUMS)
```

* Dev passed **29/29** in 221.04 s, including fixture generation,
  recovery and lift contracts, relative tables, guest imports, indirect
  transfers, stack, address and memory checks, and native executable tests.
* ASan and UBSan passed **13/13** in 121.76 s including fixture setup.
  Compiler core, CLI, contract tests and linked runtime were built with
  `-fsanitize=address,undefined -fno-sanitize-recover=all`. The selection
  exercised recovery, lifting, executable admission, guest jump, indirect,
  stack, import, checked memory and service ABI paths. Coverage excludes the
  separately emitted guest objects, research probes and standalone Dev runs.
* All **73** differential tooling tests passed, including injected cleanup
  failures. Both qualification commands reported 32 forms, 29 active
  contracts, zero validation failures and zero changes requiring review.
  The historical pilot validated. No instruction semantics or CPU-D9
  selections changed.
* Formatting, lint (157 translation units), `cpp_style`, whitespace and
  evidence checks passed. Existing optional-access, function-size and
  adjacent-parameter advisories concern unchanged sources. No suppression
  was added. The lint build excludes the research copies.

## Private application replay

Use a separate checkout of the baseline. Set `D` and `R` to that checkout's
Dev and a2-rec1 directories, and keep the research checkout's absolute
`T` and `BASIC`. Save the original tools as follows.

```bash
test "$(git rev-parse HEAD)" = "$FORGE_STYLE_BASE"
make provision PRESET=dev CACHE_ONLY=ON
make configure CMAKE_ARGS="$BASIC -DCMAKE_PROJECT_Forge_INCLUDE=$R/trace.cmake"
cmake --build "$D" --target qr_observer forge qr_trace -j5
mkdir -p "$T/base"
cp "$D/forge" "$D/qr_observer" "$D/qr_trace" "$T/base/"
```

Back in the research checkout restore its `D` and `R`. Point `P` at the
[private inputs](../a2-rec1/validation.md#input-provenance-and-replay).
This run reused the frozen A2.REC.2a files without rebuilding the images.
Keep all scratch outputs private. The CLI must exit 1 with empty stdout
and no native file. Compare the first line only because the profile contains
timing data. The replica below writes fresh samples under `T` to preserve
the published records.

```bash
for c in Debug Release; do
  mkdir -p "$T/pe/$c-1/bin"
  cp "$P/$c-1/bin/qrencode.exe" "$T/pe/$c-1/bin/"
  cp "$P/$c-1/gnu-asm.txt" "$T/pe/$c-1/"
done
pe="$T/pe/Release-1/bin/qrencode.exe"
llvm-readobj --coff-imports "$pe"
llvm-readobj --unwind "$pe"
llvm-objdump --disassemble --start-address=0x1400174c0 --stop-address=0x1400174f6 "$pe"
llvm-objdump --disassemble --start-address=0x1400178eb --stop-address=0x140017903 "$pe"
C="$T/candidate-dev"
make provision PRESET=dev BUILD_DIR="$C" CACHE_ONLY=ON
make configure BUILD_DIR="$C" CMAKE_ARGS="$BASIC -DCMAKE_PROJECT_Forge_INCLUDE=$N/probe.cmake"
cmake --build "$C" --target qr_observer qr_trace forge import_trace -j5
for stage in base candidate; do
  bindir="$T/base"
  if test "$stage" = candidate; then bindir="$C"; fi
  python3 -B "$R/measure.py" "$bindir/qr_observer" "$T/pe" "$T/records/$stage"
  for config in Debug Release; do
    (cd "$T/pe/$config-1"
     test ! -e qr-native
     rc=0
     "$bindir/forge" lift bin/qrencode.exe --executable --output qr-native --diagnostics-format json --profile >"$T/$stage-$config.out" 2>"$T/$stage-$config.jsonl" || rc=$?
     test "$rc" = 1 && test ! -s "$T/$stage-$config.out" && test ! -e qr-native)
    head -1 "$T/records/$stage/$config.jsonl" | cmp - <(head -1 "$T/$stage-$config.jsonl")
    head -1 "$T/records/$stage/$config.jsonl" | cmp - <(head -1 "$N/../a2-rec2a/evidence/candidate/$config.jsonl")
  done
done
shasum -a 256 "$T/base/"{qr_observer,forge} "$C/"{qr_observer,forge}
python3 -B "$N/verify.py" "$T/base" "$C" "$T/pe" "$T/records" | cmp - "$N/evidence/application.json"
```

The local executable hashes identify the measured builds. Debug paths and
link inputs can change these hashes in other checkouts.

| Build | qr_observer SHA-256 | forge SHA-256 |
|---|---|---|
| Base | `4ae1c4ecb624d38b9c06073ab18a32bea6ed8a5a921eb7e7e436e27db23834a6` | `313a7b94d5c9ca8a4ccce99a1218ba8d81adb6dccc530fc4c013f33091e54c33` |
| Research | `f63790b9061e26b4928d764f4e2154506effe6c45487a3594e0a59ae452d4293` | `f1ef7c37ef71f072b69691edccb5cdade7a1a0d182a4eefebfd07814ff2bee84` |

## Source applicability

The linked replay procedures ran against retained inputs only.

* [A2.1](../a2-1/README.md#replay-and-controls) passed four top-level
  checksums, 209 archive checks, 21 producer input hashes and Debug/Release
  comparisons of retained Wine streams. The two PEs match the
  [manifest](../../../../tests/differential/workloads/qrencode/images.json).
* [A2.REC.1](../a2-rec1/hosted/README.md#evidence-and-replay) passed 15
  local checksums, 6,239 archived member checks and a byte-identical hosted
  result for run `49019439309` attempt 1 at
  `eea828987befec3327db63cbe03960076b18e428`.
  [A2.REC.2a](../a2-rec2a/hosted/README.md#scope-and-replay) passed nine
  local checksums, 6,086 members and a byte-identical result in a clean
  checkout of run `49041155141` attempt 1 producer
  `c8eb38a8771b94e9851532f9d7c9035eab4ec362`.
* [A1.2a](../a1-2/fresh-campaign/README.md#retained-evidence-and-replay)
  passed archive and hosted checks, 12 controls and original source,
  Windows and native product comparisons at
  `cc1416f44c92030be9462cae783b0302219727fa`. The
  [static comparison](../a2-rec1/validation.md#a1-source-applicability)
  reproduced both recovery graphs byte for byte and verified both checked
  root IR files. Binding checks retained 134 source and 15 workload hashes,
  459 contracts including 29 active, and the original CI.6 producer
  `4229677841f8036888e3594e48a7541e592ee59c`. Of nine frozen objects,
  only `a1-exec1` differs by the earlier `qualification-closure.md`.
  This documentation-only change preserves all prior deltas from `8ad875f`.
  The [A1 preparation condition](../a1-2/prepare.py) remains unsatisfied.

All prior native evidence retains its original producer. There was no new
Windows or Wine comparison run, qrencode execution, A1 native campaign or
hosted qualification.
