# A2.REC.1 validation and replay

[Findings](README.md) · [Raw evidence checksums](evidence/SHA256SUMS) · [Fixture sources](../../../../tests/fixtures/jump.s) · [Execution and refusal controls](../../../../tests/integration/test_jump.py) · [Recovery contract](../../../../tests/unit/recovery.cpp)

## Measured recovery cost

Local arm64 macOS 26.7.3 (25G342), Xcode 27.2 (27B52), LLVM 23.1.5,
Dev/Debug Forge, Python 3.12.16 measurement driver. The rows are medians of
10 fresh processes per image and stage after one discarded warm-up each,
with builds and tests idle. The links include all samples and extrema.
The same host ran the stages in order, without randomized interleaving.

| Compiler and PE | Recovery wall, µs | Parent CPU, µs | Lifetime peak RSS at recovery end, bytes |
|---|---:|---:|---:|
| [Main Debug](evidence/base/Debug-cost.json) | 24,451.5 | 24,438.5 | 15,171,584 |
| [1a Debug](evidence/debug/Debug-cost.json) | 31,004.5 | 30,987.5 | 15,892,480 |
| [Combined Debug](evidence/both/Debug-cost.json) | 31,887.5 | 31,848 | 15,917,056 |
| [Main Release](evidence/base/Release-cost.json) | 15,269.5 | 15,265 | 13,615,104 |
| [1a Release](evidence/debug/Release-cost.json) | 15,335.5 | 15,329.5 | 13,590,528 |
| [Combined Release](evidence/both/Release-cost.json) | 16,081.5 | 16,076 | 13,598,720 |

Combined minus main was **+7.436 ms wall, +7.4095 ms CPU, +728 KiB peak
RSS** for Debug and **+0.812 ms wall, +0.811 ms CPU, −16 KiB peak RSS** for
Release. The cost includes additional reachable code up to a different
failure. Process lifetime high-water marks also include earlier work. The
small negative difference is within the observed spread. These samples
cannot isolate allocator use, prove a speedup or predict completed recovery.

[measure.py](measure.py) uses the [original A2.1 observer](../a2-1/observe.cpp)
to call the executable lift command with profiling and JSON diagnostics. It
requires the exact PE, status 1, no stdout or native output, a repeatable
diagnostic, and a closed, failed recovery stage. The profiler's stage
`complete` bit describes timing closure. The diagnostic's `recovery_complete`
describes the graph. Each JSONL retains the last run. The separate probe
never participates in timing.

As a separate check, the reviewed Dev CLI ran
`forge lift bin/qrencode.exe --executable --output qr-native --diagnostics-format json --profile`
in each first build directory. Both returned 1 with empty stdout, no output
file and a diagnostic byte-identical to the corresponding combined record.

## Local regression results

| Check | Result and scope |
|---|---|
| 1a separately, then 1b | 4/4 each including fixture generation, recovery contract, lifting contract and `guest_jump`. Before support the new synthetic jumps rejected at `0x1192` and `0x11d5` respectively. The 1a build still rejected the Release PE at its original instruction. |
| Reviewed Dev selection | 22/22 including the original jump tests, stack, indirect calls, executable admission, workspace, structural and historical tests. |
| Reviewed ASan + UBSan selection | 8/8 including setup. No sanitizer finding. Instrumented Forge core, CLI and contract executables exercised parsing, recovery, lifting and refusal paths. Generated guest objects produced separately by llc have no sanitizer coverage claim. |
| Differential tooling | 73 tests passed locally. No fresh differential workload campaign. |
| Structural and historical qualification | Both exited zero against integrated main on `b91a58e`. 32 bounded forms, 29 active observation contracts, zero validation failures, zero changes requiring contract review. Historical pilot validated. The historical support inventory still reports changed source applicability. |
| Quality | `make format-check`, `make lint` (157 translation units), `cpp_style` and `git diff --check` passed. Lint emits advisories. See the review below. |

The synthetic functions have independent linked tables with three and four
slots. Recovery is repeated, and every ordered edge is checked against the
linked word and an actual block start. Both synthetic graphs complete.
LLVM verification, baseline and O2 local guest execution cover both guest
bases, defaults, duplicate indices, dirty high bits and negative displacements.
The frame case consumes ADD carry. The held-base case traverses two returning
guests and a table-discovered loop. A corrupted nonvolatile register in the
second callee traps on that path, while a direct case still returns normally.

* Frame controls alter the frame origin, stack displacement, intervening store,
  bound, condition, scale, load addressing, CDQE, second base and ADD. A late
  EBP write, suffix entry, instruction-interior target and out-of-function
  target also reject.
* Held-base controls alter the producer width, guard, comparison, copy, load
  width, scale, ADD source and register volatility. Late conflicts include a
  different LEA, DIL and EDI writes, implicit RDI modification by REP STOSQ
  and an over-budget path. Writable data, a loader-written slot and an edge
  into the guarded suffix all reject.
* Existing controls still cover ambiguous upper bits, duplicate-entry budget
  accounting, alternate entries through another table, dynamic relocations,
  conflicting fixups, missing function extent and unexpected live targets.

## Memory and resource safety

Discovery owns the decoded map and predecessor index. The synchronous callback
borrows stable map elements during recognition and stores only the producer
RVA for the later check. The worklist and visited set have automatic lifetime
on success, refusal and exception. The distinct-position limit bounds the walk.
Pending duplicates are limited by the existing incoming edges. A repeated
predecessor cannot supply a missing producer. The existing image owner keeps
mapped bytes alive. The reader checks ranges and permissions before reading.
Its owned target vector moves into discovery, then ordered edges go to the
graph. No new raw allocation, IR lifetime, persistent cache or runtime resource
was introduced. Repeated recovery, late conflicting paths, the overlong walk,
relocation refusals and the sanitizer run exercise these relationships.
Neither application reaches complete graph publication.

Self-review simplified producer agreement, tied proof checks to their prefix,
named expected counts and duplicate positions and checked optional table
mappings in the unit test. A remaining `bugprone-easily-swappable-parameters`
advisory concerns `heldTable`'s jump and load. Its only caller passes the
terminator and the immediately recognized MOVSXD in reverse decode order.
The test checks the actual load opcode and both instruction RVAs, and refusal
tests check the diagnostic site. The shared decoded Step representation stays
in place. Existing header-style, optional-access and function-size advisories
outside the new logic remain visible. No warning was disabled.

## Input provenance and replay

The [original receipt checks](../a2-1/README.md#replay-and-controls) passed
for four top-level files, 209 archive files and 21 producer inputs. The
[offline build recipe](../../../../tests/differential/workloads/qrencode/README.md#offline-builds)
ran twice per configuration using the existing verified linux/amd64 toolchain,
with networking disabled. Local image ID
`sha256:d1b734828f626e4c55d084481085d82afa29c149baa99b633ea069e9296b9a97`
differs from archived `sha256:124202bdd2e20fb329b56f42bf2a98866973510f6d05a4819b1ba81e0e0ec778`.
All four 89-input lists matched the corresponding A2.1 receipts. Each pair
was identical and both hashes match the [frozen manifest](../../../../tests/differential/workloads/qrencode/images.json).

| PE | Bytes | SHA-256 |
|---|---:|---|
| Debug | 578027 | `5fba75f735ad237dea9bfe3f68b1fb71a32420fc852203d53d65e6bf8b77a4d5` |
| Release | 483138 | `3eb8645c604d237ea41fe2b674798933a2b6ad5c599e8ac3cf2df648601365ca` |

Use Bash in a provisioned Forge checkout. Keep the build recipe's private
`out` directory, including GNU disassembly. Set `R` to the absolute directory
of this published report, `T` to a private scratch directory under
`build/tmp`, and `LLVM_CONFIG`, `LLVM_DIR`, Conan cache and Python environment
to their provisioned values. Use a separate source checkout per revision from
the findings table. The A2.1 observer is identical across the three. The
initial local baseline used `build/dev` with its default Python discovery
and no linker cache. Subsequent builds used a temporary Dev directory and
Darwin LTO cache. An early build while the reader signature was being
changed failed on the incomplete declaration update. All reported builds
include matching declarations and definitions.

```bash
set -euo pipefail
mkdir -p "$T/bin" "$T/lto"
# Run in the integrated main checkout.
make provision PRESET=dev CACHE_ONLY=ON
make configure CMAKE_ARGS="-DCMAKE_PROJECT_Forge_INCLUDE=$PWD/docs/research/application-workloads/a2-1/observe.cmake"
cmake --build build/dev --target qr_observer -j5
cp build/dev/qr_observer "$T/bin/base"

# Run once per changed checkout with stage=debug (1a) or stage=both (reviewed).
D="$PWD/build/tmp/rec/dev"
BASIC="-DCMAKE_EXE_LINKER_FLAGS=-Wl,-cache_path_lto,$T/lto -DPython3_EXECUTABLE=$(command -v python3)"
make provision PRESET=dev BUILD_DIR="$D" CACHE_ONLY=ON
make configure BUILD_DIR="$D" CMAKE_ARGS="$BASIC -DCMAKE_PROJECT_Forge_INCLUDE=$R/trace.cmake"
cmake --build "$D" --target qr_observer qr_trace recovery_contract forge lift_contract a1_static_observer -j5
cp "$D/qr_observer" "$T/bin/$stage"
cp "$D/qr_trace" "$T/bin/$stage-trace"

# From the reviewed checkout, with all three observers available.
for stage in base debug both; do
  python3 -B "$R/measure.py" "$T/bin/$stage" "$out" "$T/final/$stage"
  for c in Debug Release; do
    cmp <(head -1 "$T/final/$stage/$c.jsonl") <(head -1 "$R/evidence/$stage/$c.jsonl")
  done
done
python3 -B "$R/verify.py" "$T/bin/debug-trace" "$out" "$T/final/debug" Debug
python3 -B "$R/verify.py" "$T/bin/both-trace" "$out" "$T/final/both" Debug Release
for path in debug/Debug both/Debug both/Release; do
  cmp "$T/final/$path-table.json" "$R/evidence/$path-table.json"
done
(cd "$R/evidence" && shasum -a 256 -c SHA256SUMS)
```

The [CMake hook](trace.cmake) adds opt-in research executables only. It
inserts two observations in a build-directory copy of the discovery unit.
Review the anchors if discovery changes. Neither production sources nor the
PEs are rewritten by the probe.

### Local commands

Use the same Dev build and tool environment. The focused filter was
`^(recovery_contract|lift_contract|guest_jump)$` after each slice. CTest
automatically includes the fixture setup. The following is the reviewed
selection, with build targets consolidated.

```bash
set -euo pipefail
cmake --build "$D" --target executable_contract lift_command forge_native_harness register_state_harness -j4
ctest --test-dir "$D" --output-on-failure --no-tests=error -j2 \
  -R '^(fixtures|recovery_contract|lift_contract|lift_command|executable_contract|executable_object|executable_readiness|discovery|lift_general|lift_cyclic_state|lift_writable_code|guest_jump|guest_indirect|guest_stack|windows_fixture_shape|differential_coverage|instruction_qualification|instruction_qualification_validation|instruction_qualification_evidence|workspace_observations|workspace_reference|cpp_style)$'
make provision PRESET=sanitize CACHE_ONLY=ON
make sanitize CMAKE_ARGS="$BASIC" CTEST_ARGS="-j2 -R ^(recovery_contract|lift_contract|lift_command|executable_contract|executable_readiness|guest_jump|guest_indirect)$"
make provision PRESET=lint CACHE_ONLY=ON
make format-check
make lint
python3 -B tests/differential/test_differential.py
base=137e807786a8c94cd017415fd80c4fbf3cadbdb3
python3 -B tests/differential/qualification.py --base-ref "$base" --format json --structural-only
python3 -B tests/differential/qualification.py --base-ref "$base" --format json
git diff --check
```

## A1 source applicability

The [A1.2a archive replay](../a1-2/fresh-campaign/README.md#retained-evidence-and-replay)
passed the archive checksums, hosted-record comparison, 12 controls, original
source bindings, Windows observations and native product comparisons at
`cc1416f44c92030be9462cae783b0302219727fa`. It reads prior evidence without
running either workload. With `H` set to that replay checkout, the reviewed
compiler reproduced the two stored recovery graphs byte for byte, including
415 Debug and 309 Release instruction sites. Both checked-root IR files passed
LLVM verification.

```bash
python3 -B "$R/bindings.py" "$H/build/inputs"
for c in Debug Release; do
  pe="$H/build/inputs/$c-1/bin/a1_adler32.exe"
  shasum -a 256 "$pe"
  "$D/a1_static_observer" "$pe" 0x1530 >"$T/$c-recovery.txt"
  cmp "$T/$c-recovery.txt" "docs/research/application-workloads/a1-cpu2/evidence/$c-recovery.txt"
  "$D/tests/lift_contract" --emit-rebased-checked "$pe" 0x1530 0x140000000 >"$T/$c-a1.ll"
  "$("$LLVM_CONFIG" --bindir)/opt" -passes=verify -disable-output "$T/$c-a1.ll"
done
```

[Binding comparison](bindings.py) against [CI.6 preflight](../../compilation-validation/ci6c3/preflight.json)
matched all 134 source hashes, 15 frozen workload hashes, the frozen PE
identities and the unchanged qualification baseline at producer
`4229677841f8036888e3594e48a7541e592ee59c`. All nine frozen objects match at
that producer. Eight remain identical today. The ninth, `a1-exec1`, differs
only by the prior addition of `qualification-closure.md`. All 459 contracts
remain, including 430 inactive predecessors and 29 active successors.

The original [A1.2 preparation check](../a1-2/prepare.py) requires a
documentation-only delta from `8ad875f`. That condition does not hold.
A2.1 added the qrencode workload and inventory tool. This change modifies
`compiler/src/lift/{cfg.cpp,jump_table.cpp,jump_table.h}`,
`tests/fixtures/jump.s`, `tests/integration/test_jump.py` and
`tests/unit/recovery.cpp`. Review these recovery and test inputs for any
candidate-level renewal. No evidence was rebound. The original CI.6 and A1
native observations remain historical. The graph comparison narrows the
impact on the frozen A1 roots.

## Reviewed native qualification proposal

The [qualification closure](hosted/README.md) accepts the one authorized
attempt on `570a163`. For A2.REC.1, success of every applicable job under
the unchanged Forge CI policy supersedes the original requirement for
16 successes. All 14 applicable jobs passed. The two policy-driven skips
are accepted for this attempt. The allocation is consumed.

1. Freeze one reviewed candidate and its integration tree. Recheck main,
   source applicability, the local controls and the mandatory job and claim
   lists. Keep both exact qrencode images as static admission progress tests.
2. Authorize at most one ordinary [CI run](../../../../.github/workflows/ci.yml)
   on that integration. Require every applicable job to succeed. Use the
   three macOS allocations (Dev, Sanitize and combined presets/quality), Linux
   quality, Windows references and Wine captures. Keep each differential
   receipt with its tested executable and retain the process, managed,
   combined and Release watchdogs of 95, 65, 160 and 95 seconds respectively.
3. Require the existing `regression-gate` and all 24 selections (19 ordinary
   and five managed). This change recognizes control flow using existing
   instruction semantics. It adds no CPU-D9 instruction claim, observation
   successor or workflow selection. Stop on any mismatch, timeout, missing
   receipt or failed gate. Preserve evidence and request review before any
   new allocation. No automatic retry.
4. Any fresh A1 campaign or qrencode execution requires its own authorization
   and admission review. The local scope was synthetic guest execution,
   sanitizers and static application inspection. The implementation phase
   ended before the separately authorized hosted campaign.

Future campaigns must follow the [hosted qualification preflight](../../../testing.md#hosted-qualification-preflight)
and determine conditional job selection against the exact integration tree
before triggering a run.
