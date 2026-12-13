# Local validation and replay

[Findings](README.md) · [Raw evidence checksums](evidence/SHA256SUMS) · [Hosted proposal](hosted.md)

## Recovery cost

On arm64 macOS 26.7.3 (25G342), Xcode 27.2 (27B52), LLVM 23.1.5 and Python
3.12.16, both Dev/Debug builds used the same toolchain and settings. With
builds and tests idle, [measure.py](../a2-rec1/measure.py) ran the uninstrumented
[A2.1 command observer](../a2-1/observe.cpp) in fresh processes. Rows give
medians in collection order, each after one discarded warm-up and ten measured
runs. Each link retains the samples and extrema.

| Source and PE | Recovery wall, µs | Parent CPU, µs | Lifetime peak RSS at recovery end, bytes |
|---|---:|---:|---:|
| [Base Debug](evidence/base/Debug-cost.json) | 31,797.5 | 31,770.5 | 15,908,864 |
| [Base Release](evidence/base/Release-cost.json) | 16,177.5 | 16,168.5 | 13,623,296 |
| [Candidate Debug](evidence/candidate/Debug-cost.json) | 46,951.5 | 46,918 | 18,063,360 |
| [Candidate Release](evidence/candidate/Release-cost.json) | 15,986.5 | 15,980.5 | 13,574,144 |

Debug adds **15.154 ms wall, 15.1475 ms CPU and 2,104 KiB peak RSS**.
It reads 109 more ordered entries across seven additional tables, partitions
main and reaches a different call failure. This comparison cannot isolate the
recognizer's cost. Release changes by −0.191 ms wall, −0.188 ms CPU and
−48 KiB, within the sample spread. Peak RSS includes earlier process activity.
The profiler marks a finished timing interval complete even on failed recovery.

## Checks

* Before the change the new [synthetic switch](../../../../tests/fixtures/jump.s)
  failed `recovery_contract` at `JMP 0x163e`. The focused candidate selection
  passed 4/4 including fixture setup. The [contract](../../../../tests/unit/recovery.cpp)
  repeated recovery, checked the load, complete graph, linked entries, duplicate
  positions and target block starts.
* [guest_jump](../../../../tests/integration/test_jump.py) verified baseline
  and O2 LLVM IR and ran generated ARM64 code at both guest bases. Both paths
  into CMP exercise indices 0–3, 4, −1, `0x80000000` and dirty high bits.
  Slot 1 returns the live guest VA, slot 2 shares the default, and slots 0
  and 3 consume ADD carry. At index 3 the earlier CMP would leave carry clear.
  All four displacements are negative. Corrupting only slot 0 after lifting
  traps while the duplicate and default still return normally.
* All 28 new static refusals passed. Twenty instruction edits cover register
  identity, mixed frame/register evidence, widths, bounds, guard, addressing,
  sign extension, bases, ADD and incoming paths including a late case backedge.
  Two storage edits make the table writable or loader-written. Six destination
  edits enter JA, the load, JMP, an instruction interior, data or another
  function. The helper checks the structured diagnostic and preserves a prior
  output sentinel. Earlier table, relocation, budget and indirect-call controls
  remain enabled.
* Final Dev selection passed **22/22**. ASan + UBSan passed **8/8** including
  fixture generation. The first expanded runs found a test-only assumption
  that all constant bytes print as hex escapes. LLVM printed two ASCII bytes
  literally. After correcting the mismatch helper, both selections passed.
  Differential tooling passed 73 tests.
* `make format-check`, `make lint` (157 translation units), `cpp_style` and
  `git diff --check` passed. The existing adjacent-parameter advisory on
  `heldTable` concerns its jump and load. The sole caller passes the terminator
  and MOVSXD in reverse decoding order. The existing load identity and failure
  location checks cover that pairing. No warning was disabled.
* Structural and historical checks against integrated main reported 32 forms,
  29 active contracts, zero validation failures and zero changes requiring
  contract review. The historical pilot validated. The CPU.3a source inventory
  remains marked changed. No instruction semantics or CPU-D9 claims changed.

## Memory and resource safety

The new predicate borrows decoded instructions from the discovery map only
during recognition. It retains no register state or pointer. The existing
image owner supplies the bounded mapped words, and discovery owns the ordered
successor vector until graph construction. No allocation, lifetime or runtime
mapping policy changed. Repeated recovery, bad targets, storage refusals and
late edges exercised these paths. Sanitizers covered the Forge compiler core,
CLI and test executables. Separately emitted guest objects have no sanitizer
coverage claim.

## Source applicability

The original A2.1 receipt checks passed for four top-level files, 209 archive
members and 21 producer inputs. Both private build pairs still match the
[frozen manifest](../../../../tests/differential/workloads/qrencode/images.json).
No rebuild, source, option, scenario or binary changes were needed. All 15
A2.REC.1 local checksums and the [hosted replay](../a2-rec1/hosted/README.md#evidence-and-replay)
passed, including 6,239 archived member checks and byte comparison of the result.

The [A1.2a replay](../a1-2/fresh-campaign/README.md#retained-evidence-and-replay)
at `cc1416f44c92030be9462cae783b0302219727fa` passed archive and hosted-record
checks, 12 controls, original source bindings and retained Windows and native
comparisons. The candidate independently reproduced both A1 recovery graphs
byte for byte and verified both checked-root IR files without running A1.

[Binding checks](../a2-rec1/bindings.py) preserved the CI.6 producer
`4229677841f8036888e3594e48a7541e592ee59c`, 134 source and 15 workload
hashes, both A1 PE identities and all 459 observation contracts (29 active).
The existing `a1-exec1` closure document remains the sole difference among
the nine frozen objects. The four new non-documentation deltas are the table
recognizer, assembly fixture, integration tests and recovery contract.
The [documentation-only applicability condition](../a1-2/prepare.py) still
fails. Historical native observations remain bound to their own producers.
No A1 campaign or qrencode execution took place.

## Reproduction

Use Bash from a provisioned checkout with the same Python, Conan cache and
LLVM tools on PATH. Follow the [prior environment and private PE setup](../a2-rec1/validation.md#input-provenance-and-replay).
Use the two source commits from the [findings](README.md) in separate
checkouts. Set `T` to a shared absolute scratch path under `build/tmp`,
`P` to private storage containing `Debug-1` and `Release-1` with
`bin/qrencode.exe` and `gnu-asm.txt`, and `N` to this report's absolute path.
For each source set `stage` to `base` or `candidate`.

```bash
set -euo pipefail
D="$PWD/build/dev"
R="$PWD/docs/research/application-workloads/a2-rec1"
mkdir -p "$T/lto" "$T/bin"
BASIC="-DCMAKE_EXE_LINKER_FLAGS=-Wl,-cache_path_lto,$T/lto -DPython3_EXECUTABLE=$(command -v python3)"
make provision PRESET=dev CACHE_ONLY=ON
make configure CMAKE_ARGS="$BASIC -DCMAKE_PROJECT_Forge_INCLUDE=$R/trace.cmake"
cmake --build "$D" --target qr_observer forge qr_trace recovery_contract lift_contract \
  a1_static_observer executable_contract lift_command forge_native_harness register_state_harness -j5
for tool in qr_observer qr_trace forge; do cp "$D/$tool" "$T/bin/$stage-$tool"; done
```

Only the research trace executable uses the build-directory copy of CFG
discovery. On the candidate, with both sets of tools available, run the
following with builds and tests idle. Use private clean input directories.
Each direct CLI invocation must exit 1 with empty stdout and no native output.
Compare the first JSONL line only because the second contains timing data.

```bash
for stage in base candidate; do
  python3 -B "$R/measure.py" "$T/bin/$stage-qr_observer" "$P" "$T/$stage"
  for c in Debug Release; do
    (cd "$P/$c-1"
     test ! -e qr-native
     status=0
     "$T/bin/$stage-forge" lift bin/qrencode.exe --executable --output qr-native \
       --diagnostics-format json --profile >"$T/out" 2>"$T/cli.jsonl" || status=$?
     test "$status" = 1 && test ! -s "$T/out" && test ! -e qr-native)
    head -1 "$T/$stage/$c.jsonl" | cmp - <(head -1 "$T/cli.jsonl")
    head -1 "$T/$stage/$c.jsonl" | cmp - <(head -1 "$N/evidence/$stage/$c.jsonl")
  done
done
python3 -B "$N/verify.py" "$T/bin/base-qr_trace" "$T/bin/candidate-qr_trace" "$P" "$T" \
  | cmp - "$N/evidence/tables.json"
(cd "$N/evidence" && shasum -a 256 -c SHA256SUMS)
```

The prior [local selection](../a2-rec1/validation.md#local-commands) and
[A1 static replay](../a2-rec1/validation.md#a1-source-applicability) apply
unchanged with `D`, `R` and `BASIC` above, `H` set to the A1 replay checkout
and `base=02fd39b6a05bc034179c6054aa9e26334de2f6ac` for both qualification
commands. Use `FORGE_STYLE_BASE` set to the same revision. The local sanitizer
build used `CMAKE_BUILD_PARALLEL_LEVEL=5`. Hosted limits are unchanged.
