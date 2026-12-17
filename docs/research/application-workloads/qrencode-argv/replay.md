# Reproducing the argv investigation

[Handoff](README.md#handoff) · [Startup](startup.md) ·
[Parent observations](../a2-crt4/replay.md#private-entry-observations)

Use Bash at the repository root on `codex/qrencode-argv-lifetime`.
The base is [draft #149](https://github.com/RecastIR/forge/pull/149)
at `3029d610076f6ceb0926470d7dfadbe5abbe8746`,
tree `0ff9b43d137c7e71599deb583d8ca33c21d112a9`.
The verified scripts and host fixture are in
`6688d28a5e3bf02dbdb595ed8aa5ba631dcb4747`, tree
`4ba1e89c5568a4fc7bbbb4509c346f28ae7313ef`. The final documentation
commit adds only Markdown.
All observations used one ordinary slot with serial checks. The scripts
reuse the installed Python 3.12.16 and Z3 5.5.0 on arm64 macOS 26.7.3.
The host checks used Apple Clang 21.0.0, CMake 4.5.1 and LLVM 23.1.5.
Use already installed tools. No download, dependency change or broad
build is part of the procedure.

## Public checks

No application binary or private observer output is needed. Each Python
observer has a 30-second timeout. The inherited solver limits are 20
seconds and 256 MiB per Z3 invocation, with a 25-second subprocess cap.
A missing, inconsistent, unknown or timed-out answer fails the check.

```bash
set -euo pipefail
umask 077
ulimit -c 0
export R="$PWD" A=docs/research/application-workloads
export P="$A/a2-rec3" C="$A/a2-crt4" D="$A/qrencode-argv"
export B=3029d610076f6ceb0926470d7dfadbe5abbe8746
export FORGE_STYLE_BASE="$B" OMP_NUM_THREADS=1 CMAKE_BUILD_PARALLEL_LEVEL=1
export FORGE_LINT_JOBS=1 PYTHONDONTWRITEBYTECODE=1
test "$(git rev-parse "$B^{tree}")" = 0ff9b43d137c7e71599deb583d8ca33c21d112a9
git diff --exit-code "$B" -- AGENTS.md compiler runtime tests cmake .github "$P" "$C"
mkdir -p "$R/build/tmp"
T=$(mktemp -d "$R/build/tmp/lifetime-XXXXXXXX")
export T TMPDIR="$T"
echo "$T"
unset PYTHONOPTIMIZE
python3.12 --version
z3 --version
check_python() {
  python3.12 -B -c 'import subprocess,sys
subprocess.run([sys.executable, "-B", "-Werror", *sys.argv[1:]], timeout=30, check=True)' "$@"
}
```

```bash
for study in startup arrivals sentinel controls lifetime; do
  check_python "$D/$study.py" > "$T/$study.out"
  check_python -O "$D/$study.py" | cmp - "$T/$study.out"
  if [[ "$study" != arrivals ]]; then cat "$T/$study.out"; fi
done
wc -l "$T/arrivals.out"
shasum -a 256 "$T/arrivals.out"
python3.12 -B -m tabnanny "$D"
```

| Check | Result in both modes |
| --- | --- |
| [Startup](startup.py) | 164 archive positions through the terminal error or `main` call, 38 pointer references, probe guest VA `0x70000b60`. |
| [Arrivals](arrivals.py) | One header and 31 data rows. SHA-256 `118b0ed7d6d066431c38a8552ba61ff65ae88c19cd72d9b257f97351c33729d0`. The final column enumerates calls between the chosen path start and the join. |
| [Sentinel](sentinel.py) | 110 positions through `d90a`. Every ordered triple for `3 ≤ n ≤ 32`, 40,920 rotations and 556,512 exchanges including 69,936 same-slot pairs. Six more full-interior rotations at 16,373 and 16,383 arguments. |
| [Negative controls](controls.py) | 63 changed operands and seven changed origins, ranges or edges rejected. All edits are to in-memory records. |
| [Lifetime](lifetime.py) | 50 bit-vector queries, 33 satisfiable and 17 unsatisfiable. Each of 17 implications has a satisfiable premise and no counterexample. Sixteen additional satisfiable cases include tight limits and deliberately lost invariants. 78 overlapping qword writes, 12 adjacent controls and three mixed-reload examples. |

The solver's token describes V, its owner, count and sentinel. String
identities, valid byte borrows, correct callbacks and lack of interfering
effects remain separate premises. `off-heap` in the reused [model](../a2-rec3/argv.smt2)
excludes the vector extent. It does not enumerate all string allocations.
The exchange experiments use abstract identifiers and compare results to
an independent slice rotation. They do not run the decoded instructions.

The following rechecks the inputs used by the argument. The historical
instruction and write ledgers stay unchanged.

```bash
(cd "$A/a2-1/evidence"; shasum -a 256 -c SHA256SUMS > "$T/checksums.log"; wc -l "$T/checksums.log")
check_python "$P/getopt_footprint.py" | cmp - "$P/getopt-writes.tsv"
for casefile in "$P/argv_proof.py" "$P/argv_controls.py" "$C/options.py" "$C/handoff.py" "$C/overlap.py"; do
  echo "$casefile"
  check_python "$casefile" > "$T/${casefile##*/}.out"
  tail -4 "$T/${casefile##*/}.out"
done
```

All four manifest hashes matched, as did the 134-site write ledger.
The [scan proof](../a2-rec3/argv_proof.py) returned 136 answers
(75 sat, 61 unsat) and five control tests passed. The
[option matrix](../a2-crt4/options.py) checked 4,928 gate cases.
The [store analysis](../a2-crt4/handoff.py) rejected 20 edits.
[Overlap checks](../a2-crt4/overlap.py) returned 108 answers
(64 sat, 44 unsat).

## Host-only process fixture

Set `LLVM_CONFIG` to the existing Forge LLVM 23.1.5 executable.
Continue in the same shell. Only the runtime archive and the focused
admission target are requested for each configuration.

```bash
test "$("$LLVM_CONFIG" --version)" = 23.1.5
L=$("$LLVM_CONFIG" --bindir)
export L ASAN_OPTIONS=halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
export SDKROOT=$(xcrun --sdk macosx --show-sdk-path)
export CXX=$(xcrun -f clang++)
export MACOSX_DEPLOYMENT_TARGET=$(sw_vers -productVersion | cut -d. -f1-2)
for mode in ordinary sanitized; do
  san=OFF
  kind=Release
  if [[ "$mode" = sanitized ]]; then san=ON; kind=Debug; fi
  cmake -S . -B "$T/$mode" -G "Unix Makefiles" -DFORGE_RUNTIME_ONLY=ON \
    -DCMAKE_BUILD_TYPE="$kind" -DBUILD_TESTING=ON -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
    -DFORGE_ENABLE_SANITIZERS="$san" -DFORGE_RUNTIME_IR_TOOLS_DIR="$L"
  cmake --build "$T/$mode" --parallel 1 --target forge_runtime runtime_process_admission
  ctest --test-dir "$T/$mode" -j1 --timeout 30 --no-tests=error --output-on-failure \
    -R '^runtime_process_admission$'
done
```

```bash
for mode in ordinary sanitized; do
  opts=(-O1 -g)
  if [[ "$mode" = sanitized ]]; then
    opts+=(-fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all)
  fi
  "$CXX" -std=c++20 -arch arm64 -Wall -Wextra -Wpedantic -Wconversion -Wshadow -Werror \
    -Iruntime/src -Iruntime/include -Itests/unit -Itests/support "${opts[@]}" \
    "$D/checkpoint.cpp" tests/support/allocation_injection.cpp "$T/$mode/libforge_runtime.a" \
    -o "$T/check-$mode"
  for pass in 1 2; do
    python3.12 -B -c 'import subprocess,sys
subprocess.run([sys.argv[1]], timeout=30, check=True)' "$T/check-$mode" \
      > "$T/$mode-$pass.out" 2> "$T/$mode-$pass.err" || { cat "$T/$mode-$pass.err"; exit 1; }
    test ! -s "$T/$mode-$pass.err"
    cmp "$T/ordinary-1.out" "$T/$mode-$pass.out"
  done
done
cat "$T/ordinary-1.out"
```

Both `runtime_process_admission` CTests passed. The [standalone
fixture](checkpoint.cpp) ran twice per configuration, with four equal
outputs and empty stderr. Each run used nine fresh managed processes.
The fixture registers only synthetic backing and checked host entry and
dispatcher functions. The first initializer records a selection. The
second calls the real managed `__getmainargs` with synthetic arguments.
No table address, handler, PE code or generated code is invoked.

| Input or change | Host finding |
| --- | --- |
| `item -MM --size=7 ASCII` and a 21-byte program name | The managed vector was copied with checked `strlen`, `malloc` and `memcpy`. An explicitly cleared, previously nonzero final slot and the saved pair survived registration, an environment write, `strchr`, `atoi`, `_stricmp`, simulated parser stores, a slot exchange and clearing the image globals. The count write left adjacent padding intact. |
| One-byte changes, duplicate interior pointer | Changes to either save, the sentinel, a borrowed suffix byte or its NUL failed the fixture's invariant. So did losing an interior member. At this placement `V+8(n+1)` was readable as the first bytes of a different allocation, the copied program name. |
| Replace V, a copied string or C after free | Each checked borrow faulted before reuse. Each address was reused with a new ID. Restoring the bytes did not restore identity. Replacing C left the application pair valid while invalidating the original CRT owner. |
| Force an allocation failure at four sites | Missing C returned OK/−1 with zero outputs. Missing V returned OK/null and the destination failed validation. A missing third copied string faulted the copy with the CRT global intact. Two failed `_onexit` registrations appended nothing and left LastError 8 and errno 12. |
| Two command limits | Both 32,766-byte inputs attained the count bounds. Each 32,767-byte predecessor was rejected with the process still in the created state. |

The fixture also checks the primary TIB, the separation of the two
CRT cells, permission failure at the import slot, and the
[stack addresses](startup.md#the-relocator-probe) via the checked access API.
Its name pointers and index, flag and slot writes are stand-ins for the
effects under study. The registry is inspected without running handlers.
Results from this host do not establish Windows semantics.

### Memory and resource safety

The process owner spans the synchronous entry and service calls. The
descriptor and input buffers remain in scope through registration,
execution and process destruction. The instance owns its heap blocks.
`block` copies an allocation ID under the instance lock
and retains no reference to a registry entry. A valid check needs the
matching identity before it reads a vector or string. Borrowed addresses
remain guest values. Release controls use checked validation, then inspect
only the new allocation after reuse.

The [allocation injector](../../../../tests/support/allocation_injection.cpp)
is linked only to the host check. It blocks allocation for the selected
service, then restores normal allocation. Each process returned the
live allocation counter to its prior value, including partial copies
and registration failure. This count covers only tracked allocations.
ASan and UBSan covered the Debug runtime archive,
host fixture, injection support and exercised admission path. They did
not cover the compiler, Python models, translated instructions, Windows
or the application.

## Focused quality checks

```bash
"$L/clang-format" --dry-run --Werror "$D/checkpoint.cpp"
"$L/clang-tidy" --config-file="$R/.clang-tidy" "$D/checkpoint.cpp" -- -std=c++20 -arch arm64 -isysroot "$SDKROOT" \
  -Iruntime/src -Iruntime/include -Itests/unit -Itests/support >"$T/checkpoint.lint" 2>&1 || { tail -40 "$T/checkpoint.lint"; exit 1; }
grep -E '(checkpoint.cpp:.*(warning|error):|warning[s]? generated|[Ss]uppressed)' "$T/checkpoint.lint" | head -18 || true
make format-check LLVM_CONFIG="$LLVM_CONFIG"
PYTHONPATH=cmake python3.12 -B -c 'import lint_scope as l; u=l.first_party_units(); print(len(l.ownership(u)),len(u))'
"$L/clang-tidy" --verify-config "--config-file=$R/.clang-tidy"
export FORGE_LINT_EVIDENCE="$T/lint-evidence"
python3.12 -B cmake/lint.py "$("$LLVM_CONFIG" --includedir)" "$L/clang-tidy" -p "$T/ordinary" \
  runtime/src/compat/crt/crt_parameters.cpp runtime/src/compat/crt/process_heap.cpp \
  tests/unit/runtime_process.cpp >"$T/focus-lint.log" 2>&1 || { tail -18 "$T/focus-lint.log"; exit 1; }
python3.12 -B - <<'PY'
import json,os
from pathlib import Path
a=json.loads(Path(os.environ["FORGE_LINT_EVIDENCE"],"analysis.json").read_bytes())
print(a["complete"],a["base"],a["workers"],{k:len(v) for k,v in a["phases"].items()})
PY
git diff --check "$B"
```

Formatting, configuration and 161/161 unit ownership checks passed.
The configured lint driver completed the three relevant whole units
with one worker. There were zero changed build units. The standalone
source is outside that database, so its formatting, warnings-as-errors
compile and clang-tidy run are explicit. The remaining local
`bugprone-suspicious-include` advisory concerns the intentional reuse
of [runtime_process.cpp](../../../../tests/unit/runtime_process.cpp)
for its process owner and checked accessors, following the
[earlier host fixture](../a2-rec3/argv_allocation.cpp). It is included
once in a separate executable. No warning was disabled. Existing
advisories in included code remain. Full `make lint`, broad sanitization,
application runs and hosted gates were outside the focused allocation.

## Optional private corroboration

For [image.py](image.py) only, export `Q` pointing to the previously
cleared absolute input root containing `Debug-1/bin/qrencode.exe`.
Use the [parent clearance and identity checks](../a2-crt4/private_input.py).
Marker checks alone do not confer clearance. The file is read-only
input to the parser and LLVM disassembler. No modified file is written.

```bash
check_python "$D/image.py"
check_python -O "$D/image.py"
```

The [Debug pin](../../../../tests/differential/workloads/qrencode/images.json)
matched before and after inspection. All 28,239 archived instruction
texts agreed, as did 74 import slots, 19 section extents and 99 DIR64
positions. At the preferred base `0x140000000` and a modeled base 4 GiB
higher, the check verified the 38 references, constants, option data,
161 signed switch entries, fourteen type names and both scanner formats.
It rejected 54 byte changes in memory and one overflowing base.

For [snapshot.py](snapshot.py) only, export `J` pointing to one retained
candidate capture directory produced by the
[parent observation recipe](../a2-crt4/replay.md#private-entry-observations).
Keep `T` set for the imported reader. This check reads the first Debug
candidate trace stderr, binding stdout and report stdout, verifies
lengths and digests, then uses the parent's diagnostic and partial-group
checks. It launches no compiler observer. The measured revision was
`5cce8b13db9c9d35b8ca42a06b1cae1618a8900c`, tree
`08eb5652a12bc1b6cf0f7c82c065c16555202f2a`.

```bash
git diff --exit-code 5cce8b13db9c9d35b8ca42a06b1cae1618a8900c "$B" -- compiler runtime cmake tests
check_python "$D/snapshot.py"
check_python -O "$D/snapshot.py"
```

Ordinary and instrumented captures gave the [same counts](README.md#what-recovery-actually-saw).
All trace data, input files, logs and build outputs stay private.
