# A2.CRT.1b · Implementation and local evidence

Implementation `ab378a5b5571addd0bbc3ffbfe381c7401556a75` follows
`2b3dd0c408721f250e07f72e45c688de823e7d33` on PR #126. The
[architecture](../../../runtime-architecture.md#returning-service-effects)
and [service guide](../../../design-guide.md) own the rules. The
[helper audit](contract.md) traces the one permitted guest write.
The [Stage 1 archive](stage1/windows.zip), [source ledger](evidence/SHA256SUMS)
and [original assessment](stage1/result.json) are unchanged.

## Exact native comparisons

The [ABI suite](../../../../tests/integration/test_service_abi.py)
builds the [native observer](../../../../tests/fixtures/stricmp-observer.cpp)
against its actual runtime archive with the preset’s SDK and instrumentation
flags. It receives the hash-checked input header only. Each row uses a
fresh managed process, the same alias and offset decisions, matching
read-only flags, 16-byte windows ending at unmapped gaps and explicit
error seeds. The observer captures the guest-visible errno bytes through
`_errno`, LastError, both windows before and after, bridge status, I32
output and fault slots. All process records are closed and destroyed.
A host observer can inspect private outputs after failure. Generated
guest execution cannot resume on that failure.

The [comparison](../../../../tests/integration/stricmp_comparison.py)
first replays all 36 members of Windows run `49121648299` attempt 1,
artifact `16679198058`, including module, lifecycle, byte-stream receipts
and reconstruction of the archived rows. It packs the **observed** signed
values as little-endian I32 and compares the bits, both error states
and every byte of both windows including surrounding sentinels. Successful
returns preserve the private fault sentinel. The comparison never derives
a replacement result from the production folding rule.

| Group | Cases | Decision |
| --- | ---: | --- |
| Startup C | 2,058 | Exact returns, including both operand orders and all byte codes |
| Explicit C | 2,058 | Same full corpus, independently compared |
| Null left, right, both | 3 | OK, `0x7fffffff`, errno 22, preserved LastError |
| Mismatch before guard | 1 | Exact return without reading beyond the mismatch |
| Inaccessible or unterminated on either side | 4 | Windows reported access violations only. Forge reports a read fault, unmapped at `0x140001000` or `0x140003000`, private result −987 and unchanged state |
| English .1252 | 2,058 | Replayed as Windows evidence only. 272 results differ from C |
| Mixed null and inaccessible | 0 Windows | [Separate policy and staged inputs](contract.md#null-returns-and-mapped-errno) |

Dev and Sanitize each matched **4,120 returns** and passed the four
checked-fault controls. The [native stream](native/observations.bin.gz)
is shared because the two outputs compared byte for byte. It expands to
445,432 bytes, SHA-256
`2f93b0606664f6f3650152d56a7350c0686760b4ca3a586d41ba1b876dd6e530`.
The [two receipts](native/receipts.json) preserve distinct runtime and
observer binary identities. Seven negative controls change a result,
LastError, errno, a window byte or sentinel, truncate the stream or
append data. Each is rejected. These window observations alone cannot
establish absence of writes elsewhere.

## Runtime and generated execution

* [Process tests](../../../../tests/unit/runtime_process.cpp) cover both
  operand orders, repeated valid and null comparisons, interior errno
  aliases, freed, unmapped, write-only and uninitialized stack bytes,
  rejected native outputs, wrong thread, foreign execution, completed
  result, expired invocation and concurrent independent occurrences.
  [Memory tests](../../../../tests/unit/runtime_memory.cpp) check catalogue
  consistency and refusal in standalone mode. Failure leaves result
  storage unchanged. Only a guest fault publishes detail.
* The [state sweep](../../../../tests/unit/runtime_memory_qualification.cpp)
  compares the captured process and address-space state for non-null and
  null cases involving overlapping errno bytes. It allows only the
  four-byte replacement on null. Both paths recorded zero allocation
  points. [Address-space tests](../../../../tests/unit/runtime_address_space.cpp)
  check range and backing separation and the 44 × 16 reservation. All
  43 previous positions matched the starting catalogue in order.
* [Import checks](../../../../tests/integration/test_imports.py) distinguish
  an entry requiring a managed artifact from an unknown export.
  [Executable tests](../../../../tests/integration/test_executable.py)
  inspect the direct and register IAT encodings and require successful
  PE-entry admission, resolved execution imports and exit 42 with empty
  streams. Baseline and O2 both returned 42 at `0x140000000` and
  `0x143210000`. The [synthetic PE](../../../../tests/fixtures/executable-stricmp.s)
  compares read-only image, stack and heap strings, checks −127 and
  equality, then uses errno as input and overlaps it on a null call.
  It compares all eight saved bytes at RSP+56 with a fresh IAT load after
  valid and null returns. A distinct `memcpy` output replaces that slot
  with another IAT value and the same read detects the change. No saved
  pointer is called.

## Application admission and predecessor controls

[Static results](native/admission.json) retain the frozen PE hashes,
public diagnostic hashes, validated table traces and positive bindings.
[Admission replay](admission.py) uses the original CLI route at PE entry
`0x14d0`. Both return 1 with empty stdout, no output product and incomplete
recovery. The only structured diagnostic change versus A2.REC.2b is the
catalogued-service flag for `_stricmp`. Profiles are checked separately.
The [successful-binding observer](binding.cpp) uses the production
PE-entry recovery callback. Its records, the prior walk observer and
the independent table trace must each agree at the two bases.

* Release in `0x17400` resolves the register call at `0x174dd` through
  slot `0x253b0` to `forge_rt_msvcrt_stricmp` with
  `ReadOnlyInputsExceptErrno`. The reload in block `0x178eb` still
  leaves the register call at `0x17901` unproved. No additional
  prerequisite surfaced before this stop. The 15 remaining deferred
  events are partial walk records, not a complete import inventory.
* Debug retains both main switch guards at `0x3beb` and `0x3d3a`
  (119 and 42 entries). There are 15 observed comparison bindings
  through `0x293b0`. The refusal remains `atoi` at `0x3c5d`, via
  thunk `0x1aff8` and slot `0x293c8`. There are 41 deferred events.

Before changing the runtime, the [original procedure](validation.md)
reproduced the historical application result and all 31 control rows
byte for byte. On the new build, [successor replay](successors.py)
matches 28 unchanged rows and checks three [new images](native/successors.json).
It verifies each predecessor PE digest before replacing exactly one
same-width synthetic import in scratch with `_stricmX`. Direct refusal
at `0x1029`, saved refusal at `0x102e` and the later unresolved site at
`0x1036` preserve their distinct precedence, unpublished output and
two-base traces. All predecessor files remain intact.

## Source applicability

* [A1.2a](../a1-2/fresh-campaign/README.md#retained-evidence-and-replay)
  passed the top-level hashes, 47 archived members, hosted summary, 12
  controls, sources, Windows and products at the retained checkout
  `cc1416f44c92030be9462cae783b0302219727fa`. The current compiler
  reproduced both checked-root recovery graphs at `0x1530` and both IR
  modules passed LLVM verification. The [CI.6 binding check](../a2-rec1/bindings.py)
  matched 134 source and 15 workload hashes, both PE identities and all
  nine original implementation objects. Eight still match the candidate.
  The prior `a1-exec1/qualification-closure.md` addition explains the ninth.
  The runtime and public headers changed, so the old documentation-only
  preparation premise cannot establish current binary behavior.
* [A2.1](../a2-1/README.md#replay-and-controls) passed four top-level,
  209 archived and 21 producer checks and paired retained Wine streams.
  The inventory remains historical. [A2.REC.1](../a2-rec1/hosted/README.md#evidence-and-replay)
  and [A2.REC.2a](../a2-rec2a/hosted/README.md#scope-and-replay) passed
  6,239 and 6,086 member checks and reproduced their original results.
  The latter used a detached checkout of `c8eb38a8771b94e9851532f9d7c9035eab4ec362`.
  This work neither rebinds their producers nor renews hosted claims.
* Structural and historical validation both returned 32 forms, 29 active
  observation contracts, zero failures and zero changes requiring review.
  The historical pilot validated. All 459 contracts remain. The standalone
  SDK-free fixture avoids changing the shared generator, CMake inventory
  or recorder sources. No instruction successor is required or activated.
  The three missing-import controls above are research successors only.

## Validation details

| Local check | Result |
| --- | --- |
| Dev | 40/40 selected CTests in 348.58 s. Process 56.32 s and managed 34.07 s. |
| Sanitize | 39/40 in 511.36 s. `guest_process_managed` timed out at 65.07 s. All other selected tests passed, including the full comparison, executable and memory sweeps. |
| Fresh Sanitize root | 6/6 in 115.48 s, one CTest worker. Both process groups passed at 55.04 s and 31.35 s (86.39 s combined) with unchanged watchdogs. The ABI comparison produced the same observation digest again. |
| Additional Dev checks | 11/11 in 96.94 s, including integer semantics, execution observation and memory operand observations. These overlap the main selection. |
| Release runtime-only | 9/9 in 3.50 s. |
| Reference and tooling | Deterministic producer manifest and PE, unchanged ZIP and ledger, 10 protocol checks, two replay tests with 11 mutations, 73 differential tests, 48 lifecycle tests and five Windows-only skips. |
| Quality | Formatting, whitespace checks and full lint over 157 translation units passed. The separately compiled observer passed warnings-as-errors and a direct clang-tidy check. |

ASan and UBSan instrumented the compiler core, CLI, runtime, C++ tests
and comparison observer. The tests exercised recovery, lowering, memory
transfers, invocation, refusal, generated calls and process retirement.
Python, the Windows reference and the separately lowered guest object
code are outside that instrumentation.

The [last managed record](native/timeout.json) is a launch of operation
208 at 64.575 s in the existing `memory_cmp32mi` O2 image batch. No
completion or memory-event publication followed in that stream.
The progress file SHA-256 is
`b9ec985b66389d4f683ec6d90bef5563a3a5249060eafe5cbe221891e2ce156a`.
The process group passed at 88.08 s, above the 75 s target. The managed
group missed both its target and watchdog. These times also exceed the
combined target. The shared machine was busy. A progress record cannot
identify the cause or establish settlement. No matching guest executable
was visible during follow-up. The [interrupted build](../../../testing.md#development-checks)
remains quarantined with its active marker, logs and captures.

Both main comparison receipts came from the original 40-test selections.
The [replay](receipts.py) checks the successful service ABI test in
each report, independently of aggregate suite status. Both runtime
hashes matched the corresponding archives. Local checks rejected a missing
preset, duplicate preset products and eight altered fields. The incomplete
Sanitize report supplies no aggregate qualification.

An initial placement of the observer under test support lacked a
compilation database entry. Placing it in the instruction fixture tree
then failed four manifest checks, and an in-flight ABI test lost the
old path. The final location is alongside the standalone fixtures. The
same manifest, coverage and ABI checks passed without inventory edits.
The Make invocation needs the doubled dollar sign in the command below.
A first invocation without it selected zero tests and was discarded.

The remaining lint advisories include the established consteval
string-throw idiom, adjacent native address parameters and before/after
state references fixed by the ABI and test harness. The constexpr
declaration matrix retains a nested rejection check so each invalid
second operand is checked against both policies. It has no runtime cost.
No warning was suppressed.

## Reproduction

Use Bash from the checkout root with the [local tool setup](../a2-rec2b/validation.md#local-setup).
The host was an Apple M2 Max, macOS 26.7.3 (25G342), Xcode 27.2,
Apple Clang 21, LLVM 23.1.5 and Python 3.12.16. Use private scratch
storage. Set `Q` to the retained private Debug-1 and Release-1 input
parent with the matching GNU disassembly. The private step below only
inspects and attempts admission. Use new output directories if a
previous build has an active marker. Retain failed reports in place.
Neither frozen application is executed or redistributed.

```bash
set -euo pipefail
export FORGE_STYLE_BASE=d162439b4e30b2feffe8c388c75e24e6527afcff
export CMAKE_BUILD_PARALLEL_LEVEL=5
A="$PWD/docs/research/application-workloads"
R="$A/a2-crt1"
T="$PWD/build/tmp/crt1b"
D="$PWD/build/dev"
mkdir -p "$T/lto"
BASIC="-DCMAKE_EXE_LINKER_FLAGS=-Wl,-cache_path_lto,$T/lto -DPython3_EXECUTABLE=$(command -v python3)"
for preset in dev sanitize lint; do make provision PRESET="$preset" CACHE_ONLY=ON; done
make configure CMAKE_ARGS="$BASIC -DCMAKE_PROJECT_Forge_INCLUDE=$R/probe.cmake"
cmake --build "$D" --target binding_observer qr_trace import_trace a1_static_observer native_abi_contract -j4
cmake --build "$D" -j4
TESTS='^(runtime_.*|native_abi_contract|native_archive_contract|recovery_contract|lift_contract|lift_command|executable_contract|executable_object|executable_readiness|guest_.*|native_executable|memory_operand_contract|differential|differential_coverage|windows_reference_lifecycle|windows_reference_reliability|windows_fixture_shape|instruction_qualification|instruction_qualification_validation|instruction_qualification_evidence|cpp_style)$'
ctest --test-dir "$D" -R "$TESTS" --output-on-failure --no-tests=error --test-output-size-passed 1048576 --output-junit "$T/dev-checked.xml" -j2
make configure PRESET=sanitize CMAKE_ARGS="$BASIC"
cmake --build build/sanitize --target native_abi_contract -j4
make sanitize CMAKE_ARGS="$BASIC" CTEST_ARGS="-j2 -R ${TESTS}\$ --test-output-size-passed 1048576 --output-junit $T/sanitize-final.xml"
python3 -B "$R/receipts.py" "$T/dev-checked.xml" "$T/sanitize-final.xml" > "$T/receipts.json"
python3 -B "$R/receipts.py" | cmp - "$R/native/receipts.json"
python3 -B "$R/supplement.py" | cmp - "$R/native/supplement.json"
python3 -B "$R/admission.py" "$D" "$Q" | cmp - "$R/native/admission.json"
python3 -B "$R/successors.py" "$D" | cmp - "$R/native/successors.json"
P=tests/differential/reference/stricmp
python3 -B "$P/build.py" "$TOOLS/llvm-23.1.5/bin" "$T/reference"
cmp "$T/reference/producer.json" "$R/evidence/producer.json"
python3 -B "$P/test_capture.py" "$T/reference/probe.exe"
python3 -B "$R/stage1/verify.py" | cmp - "$R/stage1/result.json"
python3 -B "$R/stage1/test_verify.py"
python3 -B tests/differential/test_differential.py
python3 -B tests/differential/reference/test_lifecycle.py
make format-check
make lint CMAKE_ARGS="$BASIC"
clang-tidy tests/fixtures/stricmp-observer.cpp -- -std=c++20 -isysroot "$(xcrun --show-sdk-path)" -Iruntime/include -I"$T/reference"
git diff --check "$FORGE_STYLE_BASE"
python3 -B tests/differential/qualification.py --base-ref "$FORGE_STYLE_BASE" --format json --structural-only >"$T/structural.json"
python3 -B tests/differential/qualification.py --base-ref "$FORGE_STYLE_BASE" --format json >"$T/historical.json"
```

The doubled dollar sign passed through Make preserves the final
regex anchor. For the separate local process check, use a fresh build root and
the unchanged CTest timeouts. Do not combine this with the interrupted
attempt to construct a qualification receipt.

```bash
(
export BUILD_ROOT="$T/isolated"
mkdir -p "$BUILD_ROOT/lto"
BASIC="-DCMAKE_EXE_LINKER_FLAGS=-Wl,-cache_path_lto,$BUILD_ROOT/lto -DPython3_EXECUTABLE=$(command -v python3)"
make provision PRESET=sanitize CACHE_ONLY=ON
make configure PRESET=sanitize CMAKE_ARGS="$BASIC"
cmake --build "$BUILD_ROOT/sanitize" --target native_abi_contract -j4
make sanitize CMAKE_ARGS="$BASIC" CTEST_ARGS="-j1 -R ^(guest_process_managed|guest_process|guest_service_abi|runtime_contract|native_abi_contract)\$\$ --test-output-size-passed 1048576 --output-junit $T/isolated.xml"
)
```

Use the [historical procedures](validation.md#applicability-and-successors)
at their pinned revisions. For the [static A1 check](../a2-rec1/validation.md#a1-source-applicability)
use the new Dev tools and `a2-rec1/bindings.py`. For a separate direct
comparison with the retained raw bytes, reuse both configured link lines.

```bash
python3 -B - "$T" "$R" <<'PY'
import gzip, json, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, "tests/integration")
import stricmp_comparison as legacy
temp, research = map(Path, sys.argv[1:])
for preset in ("dev", "sanitize"):
    build = Path("build", preset).resolve()
    inventory = subprocess.check_output(["ctest", "--test-dir", build, "--show-only=json-v1"])
    command, = [t["command"] for t in json.loads(inventory)["tests"] if t["name"] == "guest_service_abi"]
    i = command.index(str(build / "libforge_runtime.a"))
    with tempfile.TemporaryDirectory() as scratch:
        groups, raw = legacy.observe(Path(scratch), command[i], command[i+1:])
        assert raw == gzip.decompress((research / "native/observations.bin.gz").read_bytes())
        (temp / (preset + "-observations.bin")).write_bytes(raw)
PY
cmp "$T/dev-observations.bin" "$T/sanitize-observations.bin"
```

## Direct call measurements

After local validation finished, median wall time for an early mismatch
was 77.9–78.1 ns versus 68.1 ns for `strcmp` across the five lengths.
At four bytes, late mismatch took 257.8 versus 247.4 ns and equality
314.4 versus 304.7 ns. At 4,096 bytes both late mismatch and equality
took about 236.5 µs, within 1% of the control. CPU medians follow the
same pattern.

The [driver](measure.cpp) uses a managed invocation, the same checked
read-only mappings for both services and two NUL-terminated strings
of the indicated length excluding NUL. Inputs are lowercase `a`, with
`z` on the right at offset zero or the final character for mismatches.
The harness checks status and exact result on each call (−25, −1 or
zero). It excludes setup and retirement and includes the normal bridge,
checks and locks. Each shape warms both services, then alternates order
over nine measured pairs. Each batch makes floor(65,536 / required byte
pairs) calls. Equality includes the terminator.

[All 270 batches](native/timings.csv) record steady-clock wall and
process CPU nanoseconds. The [summary](native/timings.md) reports
median and min–max nanoseconds **per call** for each service. The
[first pass](native/concurrent.csv) overlapped the sanitizer suite.
The [second pass](native/compiling.csv) overlapped the fresh build and
had large scheduling outliers. The summary uses a third pass after both
completed. No rounds were filtered. The machine was shared
and scheduling and frequency were uncontrolled. The comparison includes
managed admission and folding together. It cannot isolate either cost
or estimate application performance. No optimization was attempted.

The runtime archive used Apple Clang Release `-O3 -DNDEBUG`, SHA-256
`f281a1a97f11e37128f26a5e829e172f7f21101259505ddfa9b83850d59e9303`.
The driver binary SHA-256 was
`eba93f5dcc0f5251ac3d2b4553b51accdd4842ff039f0f9ea7ce851a500316d2`.

```bash
cmake -S . -B "$T/runtime-only" -DFORGE_RUNTIME_ONLY=ON -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DFORGE_RUNTIME_IR_TOOLS_DIR="$(dirname "$LLVM_CONFIG")"
cmake --build "$T/runtime-only" -j4
ctest --test-dir "$T/runtime-only" --no-tests=error --output-on-failure -j2
xcrun clang++ -std=c++20 -O2 -Wall -Wextra -Werror -arch arm64 -Iruntime/include "$R/measure.cpp" "$T/runtime-only/libforge_runtime.a" -o "$T/measure"
"$T/measure" > "$T/timings.csv"
python3 -B "$R/samples.py" "$T/timings.csv"
python3 -B "$R/samples.py" | cmp - "$R/native/timings.md"
```
