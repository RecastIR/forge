# Local evidence and replay

December 13, 2026 on macOS 26.7.3 (25G342), ARM64, Xcode 27.2,
Apple clang 21.0.0, LLVM 23.1.5, Python 3.12.16, Unicorn 2.1.4.
This is local review evidence. No hosted launch, new Windows or Wine
capture, application execution or application redistribution.

## Synthetic controls

[controls.py](controls.py) starts with the unchanged
[31-image ledger](../a2-rec2b/evidence/controls.json) (SHA-256
`ae81ebfecc237d5629c054773a6a6484d40e8a81bfd2b05023f555996abd86cc`).
It rebuilds every image and checks the exported CALL site and image
digest. It checks the [three CRT successors](../a2-crt1/native/successors.json)
separately. The [candidate ledger](controls.json) records the stage,
observed bindings and published sites for 52 images. Both guest bases
agree. The earlier gates remain visible for all 31 originals.

| Input set | Ready | Direct refusal | Saved proof | Recheck | IAT ownership | Missing binding | Later register error |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original 31 | 11 | 1 | 12 | 5 | 1 | 0 | 1 |
| Uncatalogued successors | 0 | 0 | 1 | 0 | 0 | 2 | 0 |
| Additional 18 | 6 | 0 | 10 | 1 | 1 | 0 | 0 |

All 35 CLI failures preserved prior output. Each of the six recheck cases
reached provisional binding and withheld publication of the affected site.
In the compatible split control the saved proof grows from 4 states and
4 edges to 6 states and 7 edges. The resumed conflicting split reaches
the same counts and fails agreement. The table join checks both a
sequential and an explicit incoming path. [Counted examples](proof.json)

The qualified normal and null-error successors of `across` call
`_stricmp` instead of assuming preservation by GetLastError. The repeated
successor restores both arguments before each comparison. The home and
push variants still fail with a qualified service. The original
`missing_binding` direct and saved images now dispatch through the
catalogued symbol and returned 255 (low byte of −1) in eight additional
ARM64 runs. The original `missing_binding unresolved` binds both sites
but fails later on undefined RCX at `0x1036`. Its arguments were never
restored. The three byte-matched `_stricmX` successors still distinguish
missing final bindings from unresolved intervening effects.

[Maintained negative tests](../../../../tests/integration/test_imports.py)
require the exact instruction, guest bytes and stage for 34 refusals.
These cover absent initialization, conflicting slots, bypasses, resumed
and late paths, origin and width errors, changing or inherited frames,
overlap, unknown aliases, REP STOSQ, locked CMPXCHG, guest calls, output
and outgoing arguments, unresolved or unknown effects, malformed IAT
ownership and exhaustion. The
[unit suite](../../../../tests/unit/recovery.cpp) also injects controlled
edges over LLVM-decoded instructions. It isolates grounded and orphan
cycles, parallel edges including before the reload, both 256 boundaries
and direct acceptance with 257 edges. Pure contract tests cover missing
managed evidence, ambiguous identity, callback/scope and malformed
declarations, and exact stack-argument adjacency with a read-only test
declaration. No invalid runtime configuration was created.

[Native execution](../../../../tests/integration/test_executable.py)
requires complete readiness, expected imports, checked slot accesses
and the live comparison. Fifteen modes at both bases and baseline/O2
produce 60 exits of 42 with empty streams. Four independent variants
flip bit 32 of the reloaded qword in the synthetic IR while preserving
the IAT lookup. All require exit 125, empty stdout and exactly
`forge: guest control fault\n` on stderr. The comparison fixtures check
the result and errno, including errno preservation on normal input and
22 after a null return. [Eight independent omission controls](omissions.md)
also discriminated every weakened observer. No production override exists.

## Validation results

The focused Dev selection passed 15/15 (125.15 s) during development.
Review then identified a high fan-in case before the first reload.
Replaying from the CALL now charges the target phase as well as the
saved and producer phases. The final production build passed focused
recovery and imports again, including implicit and locked writes.

The full Dev and Sanitize runs started on the production commit with
the original test-only cast. The final correction changed no production
code or assertion. Fresh Dev (14.44 s) and Sanitize (25.62 s) selections
each passed fixtures, recovery and imports. The final Dev build
reproduced [proof.json](proof.json) byte for byte. All control outcomes
and omission detections matched. The candidate ledgers retain the fresh
tool hashes and final unit source hash.

[Dispatch receipts](dispatch.json) retain the native row counts and
original JUnit hashes. [CRT receipts](crt.json) check the existing 4,120
exact returns and four checked faults **per** Dev and Sanitize producer.
Successful individual test streams do not make a failed suite complete.

| Gate | Observed result |
| --- | --- |
| Dev, three CTest workers | **Failed**, 85/89. `build_config` failed. `native_console` timed out at 180.07 s. `guest_process` timed out at 95.05 s and the active-owner check refused `guest_process_managed`. The native executable suite passed in 92.95 s. |
| Sanitize, two workers | **Failed**, 88/89. Only `build_config` failed, for the same launcher mismatch. Ordinary and managed groups passed in 51.15 and 29.85 s. Console passed in 216.67 s under the sanitizer preset's existing 300 s limit. The native executable suite passed in 173.33 s, close to its 180 s watchdog. |
| Release, one worker | **Passed** 7/7 and native oracle in the combined preset gate. CTest took 105.23 s, including 62.08 s native executable and 35.37 s ordinary process. |
| Xcode | **Passed** Debug and Release builds. Fixtures and CLI passed 2/2 in each configuration. |

The dispatch receipt order is Dev, Sanitize, Release. A separate
post-run process inspection found no active Dev writer. The interrupted
Dev root remains quarantined. Independent implementation review should
evaluate the time margins and eager tracking overhead. The two failed
aggregate gates prevent a local qualification claim.

The first configuration suite failed a disposable CTest command identity
check in `test_process_inventory.py`. The virtual environment's
`sys._base_executable` named Python 3.12.16 in Homebrew's Cellar, but
the launched interpreter reported `/opt/homebrew/opt/python@3.12/bin/python3.12`.
The argument tail, preset and run matched and the recorded command
digest matched the observed launcher. Invoking that canonical interpreter
passed all 15 inventory tests. The exact enclosing
`BuildConfig.test_native_qualification_evidence` method also passed
in the fresh root. No normalization or change to the producer check
was made.

The Dev watchdog interrupted `test_store_then_faulting_load` in the
stack `store_then_load` batch. The last complete progress record was
launch 558 of the O2 guest at 94.451423 s, with no recorded outcome.
The last passed method was `test_stack_guard_and_service_failures`.
The active marker blocked the managed group. The original root and
logs remain intact. The progress record establishes neither a hang
nor a guest mismatch. Dev console output reached
`test_vfprintf_literal_image_selection` before interruption. In a separate
diagnostic run, the isolated Dev console test passed in 136.59 s under the same limit. That result
cannot complete the original gate. Dev and Sanitize overlapped local build and lint activity. Contention can
affect these times. No timeout was extended and no interrupted group
was retried to complete a receipt.

[Local differential receipts](differential.json) summarize independent
runs against the original Windows fixture artifact `16685765070`
(job `151147124793`, [source index](../a2-crt1/hosted/artifact-producers.json),
ZIP SHA-256 `c9442120fbb9581c5266fa654f625fa32e7be4e3d96b4b0a406d03e84aa4877e`).
Only copies of the extracted fixtures and reference observations went
into the isolated build. No historical producer or receipt was relabeled.
Each run's ID, stage report hash, input ID and three native tool hashes
were checked independently. These runs have separate local IDs.

* Debug with Sanitize Forge and Release with Dev Forge each validated
  100 references. In **each** configuration 82 of 82 selected functions
  passed both baseline and O2, 16 remain reference-only, and
  `runner/exit_and_stderr` and `runner/exit_nonzero` remain blocked by the
  function harness's termination semantics. The local negative stage
  passed all 26 methods. These cases do not constitute an application run.
* Differential tooling passed 73 tests. The reference lifecycle suite
  passed 48 with five Windows-only skips. The comparison probe rebuilt
  with a byte-identical producer record. Its ten synthetic protocol tests
  passed.

### Quality and historical scope

* Formatting and changed-line C++ style passed. The first full lint
  flagged a deliberate cast of 255 to the fixed-width effects enum in
  the test. The final test supplies that malformed representation via
  `std::bit_cast` and still requires exactly the invalid-binding refusal.
  Full lint then passed on all 157 translation units. No warning was
  disabled.
* Reviewed advisory findings include the optional depth in `store`
  (dominated by the saved-phase depth check), register-import metadata
  (the index is populated only after assignment), and nesting and
  size in trace, partition, guest staging and import discovery.
  Keeping edge placement beside the flow decision and the two worklists
  beside their bounds preserves the ordering under review. Header
  guards follow the surrounding pragma convention. No unrelated
  advisory cleanup was applied.
* Both structural and historical/current qualification checks against
  the integrated base returned 32 forms, 29 active contracts, zero
  validation failures and zero changes requiring contract review.
  The historical pilot validated. CPU-D9 scope is unchanged. This
  extends the proof of an existing CALL target using existing MOV,
  CALL and frame forms. Checked access, partial-register effects,
  live value, fault ordering and continuation are exercised without
  adding an instruction form or changing its semantics. No claim,
  association, workflow selection or reference was changed.
* [Earlier producers and limitations](history.md) remain separate.
  The integrated baseline reproduced the CRT admission and successor
  records. Both original A1 Adler recovery graphs matched byte for byte
  and both rebased checked-root IR files passed LLVM verification.
  This does not requalify the historical executable campaign.

## Memory and resource safety

* Each discovery attempt owns its decoded map, branch index, resolutions
  and frame facts. The span of services and resolved target references
  borrow the caller's catalogue and the analyzed image for the synchronous
  operation. Publication uses the original external-call owner. No
  temporary observer, map node or `ImportContext` is retained in a body.
* The iterative proof owns its demand map and worklists. Pointers into
  the map stay valid through insertions. Nodes are never erased during
  a walk. Reverse dependents refer only to nodes in that same map.
  RAII releases all storage on success, refusal and exception. Each
  resumed proof starts fresh. See [measured storage and limits](cost.md).
* Frame offsets are bounded before narrowing and ranges are compared
  through the checked range owner. The managed occurrence owns errno
  and pins its backing separately from the execution stack. No service,
  host borrowing, mapping, stack-mark or runtime lifetime rule changed.
  Revisit if new backing aliases, writers, reentry or provider behavior
  invalidate the [current contract](../a2-crt1/contract.md).
* ASan and UBSan instrumented the Forge compiler core, CLI, runtime and
  compiled contract binaries. The runs exercised recovery, revalidation,
  native executable generation, service ABI and memory checks. Separately
  emitted guest objects, Python, prebuilt LLVM and the input PEs have no
  instrumentation claim. An incomplete aggregate cannot certify unobserved
  paths.

## Reproduction

Use Bash from the repository root with the pinned Python environment,
cached Conan packages and the selected LLVM tools on PATH. `BASE_SRC`
is a separate checkout of the integrated SHA. `PE` is a private
[A2.1 input root](../a2-1/README.md) with `Debug-1` and `Release-1`,
including their GNU listings. Do not execute or publish those images.

```bash
set -euo pipefail
export FORGE_STYLE_BASE=827e96d753a96bbbc25a75735c802431c7b38947
export LLVM_CONFIG=$(command -v llvm-config)
export LLVM_DIR=$("$LLVM_CONFIG" --cmakedir)
N="$PWD/docs/research/application-workloads/a2-rec2b1"
A=$(dirname "$N")
T="$PWD/build/tmp/rec2b1"
mkdir -p "$T/lto"
D="$PWD/build/dev"
B="$BASE_SRC/build/dev"
BASIC="-DCMAKE_EXE_LINKER_FLAGS=-Wl,-cache_path_lto,$T/lto -DPython3_EXECUTABLE=$(command -v python3)"
(
  cd "$BASE_SRC"
  test "$(git rev-parse HEAD)" = "$FORGE_STYLE_BASE"
  make provision PRESET=dev CACHE_ONLY=ON
  make configure CMAKE_ARGS="$BASIC -DCMAKE_PROJECT_Forge_INCLUDE=$PWD/docs/research/application-workloads/a2-crt1/probe.cmake"
  cmake --build "$B" --target binding_observer qr_trace import_trace qr_observer forge executable_contract forge_startup forge_runtime invalid_artifact process_harness -j5
  python3 -B "$A/a2-crt1/admission.py" "$B" "$PE" > "$T/baseline.json"
  cmp "$T/baseline.json" "$A/a2-crt1/native/admission.json"
  python3 -B "$A/a2-crt1/successors.py" "$B" > "$T/successors.json"
  cmp "$T/successors.json" "$A/a2-crt1/native/successors.json"
)
for p in dev sanitize release xcode lint; do make provision PRESET="$p" CACHE_ONLY=ON; done
make configure CMAKE_ARGS="$BASIC"
cmake --build "$D" -j5
ctest --test-dir "$D" --output-on-failure --no-tests=error -j2 -R '^(recovery_contract|guest_imports|native_executable|guest_jump|guest_indirect|guest_stack|guest_service_abi|runtime_process_admission|runtime_memory_qualification|lift_contract|executable_readiness|executable_contract|executable_object|guest_checked_memory)$'
python3 -B "$N/controls.py" "$D" > "$T/controls.json"
python3 -B "$N/omissions.py" > "$T/omissions.json"
cmp "$T/omissions.json" "$N/omissions.json"
python3 -B "$N/probe.py" "$B" "$D" "$PE" > "$T/proof.json"
cmp "$T/proof.json" "$N/proof.json"
python3 -B "$N/measure.py" "$B" "$D" "$PE" > "$T/cost.json"
python3 -B "$N/frame_cost.py" "$PE" "Record actual concurrent load here" > "$T/frame_cost.json"
```

The diagnostic observer compiles disposable copies with the configured
Dev flags. It records existing decisions, links them before the original
archive, checks both bases against the ordinary executable contract and
checks the preferred-base CLI failure. Trace positions, edge counts,
payloads and `sizeof` reflect this toolchain. Rebuilt host binaries may
differ by location. Compare control dispositions and pinned PE identities
separately from tool hashes. New timings will vary.

Run each gate separately on an eligible clean build. Preserve original
JUnit, progress, active markers, memory captures and output on failure.
Follow the [interruption policy](../../../testing.md). The receipt audits
read original JUnits and cannot replace a failed gate.

```bash
make format-check
make lint CMAKE_ARGS="$BASIC"
python3 -B tests/differential/test_differential.py
python3 -B tests/differential/qualification.py --base-ref "$FORGE_STYLE_BASE" --format json --structural-only > "$T/structural.json"
python3 -B tests/differential/qualification.py --base-ref "$FORGE_STYLE_BASE" --format json > "$T/historical.json"
CMAKE_ARGS="$BASIC" CTEST_PARALLEL_LEVEL=3 ./tools/test-forge.sh --native-dev
CMAKE_ARGS="$BASIC" CTEST_PARALLEL_LEVEL=2 ./tools/test-forge.sh --native-sanitize
CMAKE_ARGS="$BASIC" CTEST_PARALLEL_LEVEL=1 ./tools/test-forge.sh --native-presets
python3 -B "$N/receipts.py" build/{dev,sanitize,release}/required-tests.xml
python3 -B "$A/a2-crt1/receipts.py" build/{dev,sanitize}/required-tests.xml
git diff --check "$FORGE_STYLE_BASE" HEAD
```

For the isolated follow-up use the same provisioned toolchain. On this
host `TOOLS` names the directory containing the pinned Python virtual
environment. `H` names the extracted A2.CRT.1c replay root from
[history.md](history.md). The diagnostic build used a separate
`BUILD_ROOT` and the following interpreter selection.

```bash
export BUILD_ROOT="$T/final" CMAKE_BUILD_PARALLEL_LEVEL=2
export PYTHONPATH="$TOOLS/venv/lib/python3.12/site-packages"
P=/opt/homebrew/opt/python@3.12/bin/python3.12
CLEAN_ARGS="-DCMAKE_EXE_LINKER_FLAGS=-Wl,-cache_path_lto,$T/lto -DPython3_EXECUTABLE=$P"
"$P" -B tests/integration/test_process_inventory.py
for p in dev sanitize; do
  make provision PRESET="$p" CACHE_ONLY=ON
  make configure PRESET="$p" CMAKE_ARGS="$CLEAN_ARGS"
  cmake --build "$BUILD_ROOT/$p" -j2
  ctest --test-dir "$BUILD_ROOT/$p" --output-on-failure --no-tests=error -R '^(recovery_contract|guest_imports)$'
done
"$P" -B - "$BUILD_ROOT/dev" <<'PY'
import json, subprocess, sys, unittest
tests = json.loads(subprocess.check_output(["ctest", "--test-dir", sys.argv[1], "-N", "--show-only=json-v1"]))["tests"]
cmd, = [row["command"] for row in tests if row["name"] == "build_config"]
assert cmd[:2] == [sys.executable, "-B"]
sys.argv = cmd[2:]
sys.path.insert(0, "tests/integration")
import test_build
suite = unittest.TestSuite([test_build.BuildConfig("test_native_qualification_evidence")])
assert unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()
PY
python3 -B "$N/omissions.py" > "$T/final-omissions.json"
python3 -B "$N/controls.py" "$BUILD_ROOT/dev" > "$T/final-controls.json"
python3 -B "$N/probe.py" "$B" "$BUILD_ROOT/dev" "$PE" > "$T/final-trace.json"
cmp "$N/proof.json" "$T/final-trace.json"
python3 -B tests/differential/reference/test_lifecycle.py
R=tests/differential/reference/stricmp
python3 -B "$R/build.py" "$TOOLS/llvm-23.1.5/bin" "$T/reference"
cmp "$T/reference/producer.json" "$A/a2-crt1/evidence/producer.json"
python3 -B "$R/test_capture.py" "$T/reference/probe.exe"
ctest --test-dir "$BUILD_ROOT/dev" -R '^native_console$' -j1 --no-tests=error --output-on-failure
W="$H/reports/artifacts/windows-x64-inputs"
cp -R "$W/fixtures" "$W/differential" "$BUILD_ROOT/"
export FORGE_DIFF_INPUT_ARTIFACT=16685765070 FORGE_DIFF_JOBS=2
./tools/test-forge.sh --differential-negative
./tools/test-forge.sh --differential-release
./tools/test-forge.sh --differential-debug
```

For the A1 static check use the replayed A1.2a checkout as `A1`.
The measurement helper supplies the same Dev contract compile and
link recipe to the original read-only A1 observer.

```bash
python3 -B - "$N" "$T" "$D" <<'PY'
from pathlib import Path
import sys
n, t, d = map(Path, sys.argv[1:])
sys.path.insert(0, str(n))
import measure
measure.SOURCE = n.parent / "a1-1/observe.cpp"
measure.observer(d, t / "a1_static_observer")
PY
for c in Debug Release; do
  pe="$A1/build/inputs/$c-1/bin/a1_adler32.exe"
  "$T/a1_static_observer" "$pe" 0x1530 > "$T/$c-recovery.txt"
  cmp "$T/$c-recovery.txt" "$A/a1-cpu2/evidence/$c-recovery.txt"
  "$D/tests/lift_contract" --emit-rebased-checked "$pe" 0x1530 0x140000000 > "$T/$c-a1.ll"
  opt -passes=verify -disable-output "$T/$c-a1.ll"
done
```
