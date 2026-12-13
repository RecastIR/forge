# Local validation at the reference boundary

The candidate adds an opt-in reference package and documentation to
`d162439b4e30b2feffe8c388c75e24e6527afcff`. No production, generator,
workflow, gate or historical evidence file changed. Local host was
macOS arm64 26.7.3 (25G342), Xcode 27.2 (27B52), LLVM 23.1.5,
Python 3.12.16 and Unicorn 2.1.4.

These results apply to preparation revision
`775e55f045275cccb29f6f31fabe07a6dc544c97`. See the
[subsequent Stage 1 record](stage1/README.md) for the independent
Windows capture and offline checks.

## Results

| Check | Result |
| --- | --- |
| [Two cross-builds](reference.md#rebuild-without-windows) | Identical PE and producer manifests. C11 warnings-as-errors, import inventory, disassembly review and targeted Clang static analysis passed. |
| [Observer tests](../../../../tests/differential/reference/stricmp/test_capture.py) | [10/10 passed](evidence/protocol.log) using synthetic records. Includes all group layouts, signed values, observed effects, protocol/order mutations, bad PE, module and locale identities, incomplete failures, bad ownership and timeout without campaign publication. |
| Dev | 24/24 passed in 126.80 s. First invocation passed 23 with `native_abi_contract` missing from the default build. Built the excluded target explicitly and reran the whole selection. |
| ASan and UBSan | 15/15 passed in 110.12 s. Instrumented compiler core, CLI, runtime and contract tests with `-fsanitize=address,undefined`. Exercised recovery, import lowering, runtime memory, process admission, string, stack, checked-memory and ABI controls. Separately generated guest objects, Python and the Windows PE are outside this instrumentation. |
| Existing tooling | Differential 73/73 passed. Reference lifecycle 48 passed with five Windows-only skips. Structural and historical checks each returned 32 forms, 29 active contracts, no validation failures and no changes requiring review. Historical pilot validated. |
| Quality | Formatting, C++ style, lint over 157 translation units and whitespace checks passed. Existing lint advisories include nesting and ignored-result warnings in unchanged targets. The cross-built C probe is outside that compilation database. |
| A2.REC.2b | All 31 original synthetic control rows and both application traces matched the retained files byte for byte. These include existing ARM64 controls, with no execution through a reload-derived target. |

During preparation no independent Windows call, Wine execution, native `_stricmp` comparison,
new service cost measurement, hosted allocation, application execution or
new A1 campaign took place. No production adapter exists to benchmark.

## Reproduction

Use Bash at the root with the [provisioned environment](../a2-rec2b/validation.md#local-setup)
and cached dependencies. Run the [producer checks](reference.md#rebuild-without-windows)
first, retaining `P`, `R` and the private temporary `T`. The following
includes the explicit target identified by the first Dev run.

```bash
export FORGE_STYLE_BASE=d162439b4e30b2feffe8c388c75e24e6527afcff
export CMAKE_BUILD_PARALLEL_LEVEL=5
D="$PWD/build/dev"
A="$PWD/docs/research/application-workloads"
N="$A/a2-rec2b"
mkdir -p "$T/lto"
BASIC="-DCMAKE_EXE_LINKER_FLAGS=-Wl,-cache_path_lto,$T/lto -DPython3_EXECUTABLE=$(command -v python3)"
clang --target=x86_64-pc-windows-msvc -std=c11 -Wall -Wextra -Werror -ffreestanding -fno-builtin \
  --analyze -Xanalyzer -analyzer-output=text -I "$T/one" "$P/probe.c"
make provision PRESET=dev CACHE_ONLY=ON
make configure CMAKE_ARGS="$BASIC -DCMAKE_PROJECT_Forge_INCLUDE=$N/probe.cmake"
cmake --build "$D" -j5
cmake --build "$D" --target qr_observer qr_trace import_trace a1_static_observer -j5
cmake --build "$D" --target native_abi_contract -j3
ctest --test-dir "$D" --output-on-failure --no-tests=error -j2 -R '^(fixtures|runtime_contract|runtime_c_smoke|runtime_ir_smoke|runtime_memory_qualification|runtime_process_admission|native_abi_contract|native_archive_contract|recovery_contract|lift_contract|executable_contract|executable_readiness|guest_imports|guest_indirect|guest_stack|guest_checked_memory|guest_lstrlen|guest_service_abi|memory_operand_contract|native_executable|instruction_qualification|instruction_qualification_validation|instruction_qualification_evidence|cpp_style)$'
make provision PRESET=sanitize CACHE_ONLY=ON
make sanitize CMAKE_ARGS="$BASIC" CTEST_ARGS="-j2 -R ^(runtime_contract|runtime_process_admission|runtime_memory_qualification|recovery_contract|lift_contract|executable_contract|executable_readiness|guest_imports|guest_indirect|guest_stack|guest_checked_memory|guest_lstrlen|guest_service_abi|memory_operand_contract)$"
make provision PRESET=lint CACHE_ONLY=ON
make format-check
make lint
python3 -B tests/differential/test_differential.py
python3 -B tests/differential/reference/test_lifecycle.py
python3 -B tests/differential/qualification.py --base-ref "$FORGE_STYLE_BASE" --format json --structural-only >"$T/structural.json"
python3 -B tests/differential/qualification.py --base-ref "$FORGE_STYLE_BASE" --format json >"$T/historical.json"
git diff --check "$FORGE_STYLE_BASE" HEAD
```

## Private admission

Both [frozen image hashes](../../../../tests/differential/workloads/qrencode/images.json)
matched. Both ordinary CLI attempts at PE entry `0x14d0` returned 1,
empty stdout, no output and `LIFT_UNSUPPORTED_CONTROL_FLOW`. Replaying
the [original verifier](../a2-rec2b/verify.py) with the same current
probe for both trace passes compares the historical baseline diagnostic
to the new candidate and checks both bases, `0x140000000` and `0x143210000`.
The [retained result](../a2-rec2b/evidence/application.json) matches exactly.

* Release still finds slot `0x253b0` and defers the unsupported binding at
  `0x174dd`. The reported failure at `0x17901` remains in block `0x178eb`.
  There is no qualified first call or additional discovered prerequisite.
* Debug validates both main guards at `0x3beb` and `0x3d3a`. The `atoi`
  failure remains at `0x3c5d` via `0x1aff8` and slot `0x293c8`.

Point `Q` to the existing private Debug-1 and Release-1 parent with
the matching GNU disassembly. Keep this scratch area private.

```bash
(cd "$N/evidence" && shasum -a 256 -c SHA256SUMS)
mkdir -p "$T/records/candidate"
for c in Debug Release; do
  mkdir -p "$T/pe/$c-1/bin"
  cp "$Q/$c-1/bin/qrencode.exe" "$T/pe/$c-1/bin/"
  cp "$Q/$c-1/gnu-asm.txt" "$T/pe/$c-1/"
  (cd "$T/pe/$c-1"
   test ! -e qr-native
   rc=0
   "$D/forge" lift bin/qrencode.exe --executable --output qr-native --diagnostics-format json --profile >"$T/$c.out" 2>"$T/records/candidate/$c.jsonl" || rc=$?
   test "$rc" = 1 && test ! -s "$T/$c.out" && test ! -e qr-native)
done
cp -R "$N/evidence/base" "$T/records/"
python3 -B "$N/verify.py" "$D" "$D" "$T/pe" "$T/records" >"$T/application.json"
cmp "$T/application.json" "$N/evidence/application.json"
python3 -B "$N/controls/run.py" "$D" >"$T/controls.json"
cmp "$T/controls.json" "$N/evidence/controls.json"
```

## Applicability and successors

* [A2.1](../a2-1/README.md#replay-and-controls) passed four top-level
  hashes, 209 archived files, 21 producer inputs and paired retained
  Debug/Release Wine stream comparisons.
* [A2.REC.1](../a2-rec1/hosted/README.md#evidence-and-replay) and
  [A2.REC.2a](../a2-rec2a/hosted/README.md#scope-and-replay) passed the
  published replay procedures. Checked 6,239 and 6,086 member hashes
  respectively and reproduced both results byte for byte at the original
  producer identities. The latter used a clean detached checkout of
  `c8eb38a8771b94e9851532f9d7c9035eab4ec362`.
* [A1.2a replay](../a1-2/fresh-campaign/README.md#retained-evidence-and-replay)
  passed both top-level hashes, 47 archive checks, the hosted summary and
  original source, Windows and product comparisons. Used the pre-existing
  extracted inputs at `cc1416f44c92030be9462cae783b0302219727fa`.
  [Static applicability](../a2-rec1/validation.md#a1-source-applicability)
  matched both recovery graphs and verified both checked root IR modules.
  No native evidence was rebound.
* [CI.6 bindings](../a2-rec1/bindings.py) retain 134 source and 15 workload
  hashes, the same 459 contracts including 29 active, and the previously
  documented additional A1.EXEC.1 closure file. The new opt-in producer
  changes none of those sources. A future edit to `tests/fixtures/generate.py`
  touches **all 29 active observation scopes and 29 dependent forms** in
  [the associations](../../../../tests/differential/qualification-associations.json).
  Preserve every predecessor. Submit exact source deltas, observation and
  form transitions for review before activation. Reassess recorder identities
  separately if `test_process.py` changes. Do not weaken a source scope,
  substitute this reference for an instruction claim, or refresh a historical
  observation in place.
