# Reproducing the local measurements

Run in Bash from the corrected checkout. Use separate clean integrated
and reviewed sources (`BASE_SRC`, `REVIEW_SRC`) at the [recorded revisions](README.md).
`PE` is the private [A2.1](../../a2-1/README.md) directory with
`{Debug,Release}-1/bin/qrencode.exe` and listings. It is read only.
`TOOLS` names the existing provisioned Forge tool directory. Each build
uses its own clean root under that checkout. Do not reuse the original
Dev root or any interrupted producer.

The local machine used an Apple M2 Max, Darwin arm64 (macOS 26.7.3),
Xcode 27.2, Apple Clang 21, CMake 4.5, LLVM 23.1.5, Python 3.12.16
and Unicorn 2.1.4. This is local evidence. Host tool digests and the
source, recipe and observer hashes for the timed arms are in
[cost.json](cost.json). [trace.json](trace.json) identifies the separate
instrumented observers. For publication the measured rows were reflowed,
the local tool prefix is written as `$TOOLS`, and the temporary directory
and build directory prefixes in subtest labels as `$TMPDIR` and `$BUILD`. The unformatted local trial SHA-256
is `c9121b1ec597d5c7cd63868aa21679e990d234e3b0ccffdd0d5308fc4c4116cc`. The llvm-readobj SHA-256
is `f6fac4c8aa986e878b22eddbf57729fb7e9fd4174e817c25df593334cb36b63c`.
Paths and rebuilt binary hashes can vary.
Compare the source digests, frozen PE hashes and proof records as well.

```bash
set -euo pipefail
export ROOT=$PWD FORGE_STYLE_BASE=827e96d753a96bbbc25a75735c802431c7b38947
test "$(git -C "$BASE_SRC" rev-parse HEAD)" = "$FORGE_STYLE_BASE"
test "$(git -C "$REVIEW_SRC" rev-parse HEAD)" = 3e6105148dd437e97d2b4304b1b361899e0b2557
export T="$ROOT/build/tmp/rec2b1a" N="$ROOT/docs/research/application-workloads/a2-rec2b1"
export F="$N/follow-up" P=/opt/homebrew/opt/python@3.12/bin/python3.12
export CONAN_HOME="$TOOLS/conan-cache" LLVM_CONFIG="$TOOLS/llvm-23.1.5/bin/llvm-config"
export LLVM_DIR=$("$LLVM_CONFIG" --cmakedir)
export PATH="$TOOLS/venv/bin:$TOOLS/llvm-23.1.5/bin:$PATH"
export PYTHONPATH="$TOOLS/venv/lib/python3.12/site-packages"
export CMAKE_BUILD_PARALLEL_LEVEL=3
export BUILD_ROOT=$T/focus B=$BASE_SRC/build/tmp/rec2b1a/focus/dev
export R=$REVIEW_SRC/build/tmp/rec2b1a/focus/dev D=$T/focus/dev
export CMAKE_ARGS="-DPython3_EXECUTABLE=$P -DCMAKE_EXE_LINKER_FLAGS=-Wl,-cache_path_lto,$T/lto"
mkdir -p "$T/lto"
"$P" -B - <<'PY'
import subprocess, sys
p = "/opt/homebrew/opt/python@3.12/bin/python3.12"
child = subprocess.check_output([sys._base_executable, "-c", "import sys; print(sys.executable)"], text=True)
assert p == sys.executable == sys._base_executable == child.strip()
PY
"$P" -B tests/integration/test_process_inventory.py
for src in "$REVIEW_SRC" "$BASE_SRC" "$ROOT"; do
  (cd "$src"
   export BUILD_ROOT="$src/build/tmp/rec2b1a/focus"
   make provision PRESET=dev CACHE_ONLY=1
   make configure PRESET=dev
   if test "$src" = "$ROOT"; then
     "$P" -B "$F/interpreter.py" "$D"
     cmake --build "$D" -j3
     "$P" -B "$F/interpreter.py" "$D" --built
   else
     cmake --build "$BUILD_ROOT/dev" -j3 --target forge executable_contract
   fi)
done
"$P" -B "$N/controls.py" "$D" > "$T/controls.json"
"$P" -B "$F/omissions_followup.py" > "$T/omissions.json"
"$P" -B "$F/host.py"
"$P" -B "$F/host.py" "$$" "$T/cost.done" > "$T/cost.host" &
monitor=$!
trap 'touch "$T/cost.done"' EXIT
"$P" -B "$F/bench.py" "$B" "$R" "$D" "$PE" > "$T/cost.json"
touch "$T/cost.done"
wait "$monitor"
trap - EXIT
"$P" -B "$F/trace.py" "$B" "$R" "$D" "$PE" > "$T/trace.json"
"$P" -B "$F/stats.py" "$T" > "$T/tables.md"
```

[bench.py](bench.py) verifies the exact original assembly inputs,
derives one separate 254-entry duplicate-edge case, compiles the
two disposable alternatives, and records the warm-ups, arm order
and every measured tuple. Its measured interval uses uninstrumented
archives. The [trace](trace.py) compiles separate objects for counting.
Allocation rows list site or entry RVA in decimal, then live block and
byte counts before and after the region. All application checks stop
at static recovery.

## Focused watchdog diagnosis

Run the following separately from other heavy work. [host.py](host.py)
checks for active build and test tools before starting and samples
every ten seconds. Rows contain epoch nanoseconds, load averages,
matching tool counts, and processes sampled at ≥50% CPU with unrelated
tool names suppressed. A sample cannot rule out every short overlap.
[profile_native.py](profile_native.py) modifies a temporary copy of the
opt-in profiler. Only synthetic test inputs are copied to scratch.
Neither the hook nor the profiler environment is present in the
aggregate campaign. Keep diagnostics and stop if a watchdog fires.

```bash
for s in "$ROOT" "$REVIEW_SRC"; do
 (cd "$s"
 export BUILD_ROOT="$s/build/tmp/rec2b1a/focus"
 name=$(basename "$(dirname "$s")")
 make provision PRESET=sanitize CACHE_ONLY=1 > "$T/$name.san.log" 2>&1
 make configure PRESET=sanitize >> "$T/$name.san.log" 2>&1
 "$P" -B "$F/interpreter.py" "$BUILD_ROOT/sanitize" >>"$T/interpreter.log" 2>&1
 cmake --build "$BUILD_ROOT/sanitize" -j3 --target forge executable_contract invalid_artifact process_harness forge_startup forge_runtime recovery_contract lift_contract >>"$T/$name.san.log" 2>&1 || { tail -27 "$T/$name.san.log"; exit 1; }
 tail -2 "$T/$name.san.log")
done
"$P" -B "$F/profile_native.py" "$T/hooks"
for selection in reviewed corrected console; do
 case "$selection" in
 reviewed) build="${R%/*}/sanitize"; suite=native_executable; workers=2 ;;
 corrected) build="$BUILD_ROOT/sanitize"; suite=native_executable; workers=2 ;;
 console) build="$D"; suite=native_console; workers=3 ;;
 esac
 "$P" -B "$F/host.py" > "$T/$selection.host" || { cat "$T/$selection.host"; exit 1; }
 "$P" -B "$F/host.py" "$$" "$T/$selection.done" >> "$T/$selection.host" &
 monitor=$!
 trap 'touch "$T/$selection.done"' EXIT
 mkdir "$T/$selection"
 date -u
 FORGE_CTEST_PROFILE_DIR="$T/$selection" PYTHONPATH="$T/hooks:$PYTHONPATH" CTEST_PARALLEL_LEVEL="$workers" ctest --test-dir "$build" -C Debug --output-on-failure --no-tests=error --output-junit "$T/$selection.xml" -R "^$suite$" > "$T/$selection.log" 2>&1 || { tail -18 "$T/$selection.log"; exit 1; }
 tail -7 "$T/$selection.log"
 touch "$T/$selection.done"
 wait "$monitor"
 trap - EXIT
done
for selection in reviewed corrected console; do
 case "$selection" in
 reviewed|corrected) br="${R%/*}/sanitize"; bc="$BUILD_ROOT/sanitize";;
 console) br="$R"; bc="$D";;
 esac
 "$P" -B "$F/profile_native.py" "$T/$selection" "$br" "$bc" > "$T/$selection.profile.json"
done
```

The profiler replays the original recovery observer once per distinct
input hash, base argument and method, for each matching build. It checks
input hashes and equal exit dispositions. The CLI default is the
preferred image base. The groups include invocation multiplicity.
Summing the first stage times with those weights estimates the size of
recovery. Timing this separately keeps the test commands unchanged.
Do not add this estimate to elapsed command times. The archive and
observer digests identify the replay.
