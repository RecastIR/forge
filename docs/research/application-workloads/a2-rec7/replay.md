# Replay checked AOT call selection

[Results and limits](README.md) · [Recorded costs](costs.tsv) ·
[Corrected #157 procedure](../a2-rec5-release/replay.md#review-regression-checks)

Use one exclusive Forge slot on the Mac, coordinated with #156. Stop if the slot
is busy or a check fails. Run the public blocks in one Bash shell at the clean
candidate root. Use the existing absolute `LLVM_CONFIG` for LLVM/LLD 23.1.5.
No network or application input is needed. Each probe runs in the foreground
with a 30-second timeout. Builds and entire suites take longer. The measurement
host was arm64 macOS 26.7.3 (25G342), SDK 27.3, Apple Clang 21.0.0
(clang-2100.5.3.3), Python 3.12.16 and CMake 4.5.1.

## Public setup

```bash
set -euo pipefail
umask 077
ulimit -c 0
unset PYTHONOPTIMIZE Q RECEIPT
export GIT_NO_LAZY_FETCH=1 PYTHONDONTWRITEBYTECODE=1
export CMAKE_BUILD_PARALLEL_LEVEL=1 FORGE_LINT_JOBS=1 OMP_NUM_THREADS=1
export ASAN_OPTIONS=halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
export BASE=1269f9182dd6345993101a90b4e0402c195eb122
export PIN=554f38bb9b7cf0e53107b781e3d4ddbbb1dfb761
export H=$(git rev-parse HEAD) FORGE_STYLE_BASE="$PIN"
export R="$PWD" A=docs/research/application-workloads
export D="$R/$A/a2-rec5-release" X="$R/$A/a2-rec7"
test -z "$(git status --porcelain)"
git merge-base --is-ancestor "$BASE" "$PIN"
git merge-base --is-ancestor "$PIN" "$H"
test "$(git rev-parse "$PIN^{tree}")" = 5670efde67b480ff09dfd3601c94e8ab21b1bf91
test "$(git rev-parse "$H:compiler")" = 2ef08f46ba810af9ce602b6961aa9218ea82519d
git diff --exit-code 44755c5dd398b0f9f916d59c10498cde2a244df8 -- compiler tests runtime cmake
git show -s --format='%H %T %P' "$H"
export LLVM_CONFIG
test "$("$LLVM_CONFIG" --version)" = 23.1.5
export L=$("$LLVM_CONFIG" --bindir)
export CXX=$(xcrun --sdk macosx --find clang++)
export SDKROOT=$(xcrun --sdk macosx --show-sdk-path)
export MACOSX_DEPLOYMENT_TARGET=$(sw_vers -productVersion | cut -d. -f1-2)
mkdir -p "$R/build/tmp"
session=$(mktemp -d "$R/build/tmp/dispatch-XXXXXXXX")
export B="$session/reference" T="$session/candidate"
export O="$T/checkpoint" TMPDIR="$T"
mkdir -p "$O" "$B/source" "$B/checkpoint"
git archive "$PIN" compiler runtime/include runtime/src cmake tests "$A/a2-rec5-release" |
  tar -xf - -C "$B/source"
sed -n '/^cat > .*focus.bash.*BASH/,/^BASH$/p' "$A/a2-rec3/replay.md" |
  sed '1d;$d;s/integer,local_call})/integer,local_call,frame_store})/;s/-fuse-ld=/--ld-path=/' > "$T/focus.bash"
echo "40501d9342a30fdc77b120faeef902bf82f8e7dd9ea5d1473eedfe789388d71d  $T/focus.bash" |
  shasum -a 256 -c -
cp "$T/focus.bash" "$B/focus.bash"
```

## Focused compiler checks

The reference compiles the archived #157 tests and sources with separate
objects, temporary files and link cache. The candidate uses the same flags.
Run the [stock contracts](../a2-rec5-release/contracts.bash) in both trees.
The [native probe](scalar.cpp) exercises the unchanged resolver with a host
callback. No generated code runs.

```bash
dispatch_contracts() (
  cd "$R"
  for mode in focus san; do
    bash "$T/focus.bash" "$mode"
    "$L/opt" -passes=verify -disable-output "$T/$mode/native-abi.ll"
    python3.12 -B -Werror tests/integration/test_local_call.py \
      "$T/$mode/out/contract" "$L/llvm-mc" "$L/lld-link" "$L/llvm-dlltool" -v
  done
  bash "$D/contracts.bash" focus san
)
(
  export R="$B/source" T="$B" TMPDIR="$B" D="$B/source/$A/a2-rec5-release"
  dispatch_contracts
)
dispatch_contracts
bash "$X/scalar.bash" focus san
```

## Observers and comparisons

The first loop rebuilds the #152 comparison required by #157. Both candidate
and reference use that same checked binary for the old control. The new
comparison uses #157 as its baseline. The plain reports use unmodified compiler
objects. The [additional logging](instrument.py) lives in disposable copies.
`pair-trace` is a separate synthetic executable. `on` and `on-trace` have no
fixture configuration.

```bash
(
  export H="$PIN" T="$B" O="$B/checkpoint" TMPDIR="$B"
  for mode in ordinary instrumented; do
    for side in base head; do
      bash "$D/observers.bash" "$side" "$mode"
      (cd "$O/$side-$mode" && shasum -a 256 -c SHA256SUMS)
    done
    bash "$D/reverse.bash" "$mode"
  done
  python3.12 -B -Werror "$B/source/$A/a2-rec5-release/fresh.py"
)
for mode in ordinary instrumented; do
  bash "$D/observers.bash" head "$mode"
  (cd "$O/head-$mode" && shasum -a 256 -c SHA256SUMS)
  (cd "$B/checkpoint/base-$mode" && shasum -a 256 -c SHA256SUMS)
  mkdir -p "$O/base-$mode/out"
  cp "$B/checkpoint/base-$mode/out/report" "$O/base-$mode/out/report"
  cmp "$B/checkpoint/base-$mode/out/report" "$O/base-$mode/out/report"
  bash "$D/reverse.bash" "$mode"
done
python3.12 -B -Werror "$D/fresh.py"
bash "$X/observers.bash"
python3.12 -B -Werror "$X/synthetic.py"
bash "$X/measure.bash" focus san
python3.12 -B -Werror "$X/costs.py"
echo "c95b62c1bb8f0a865a8c4acc858a1c1fd6a280b570b4748a6b4a730d4474244c  $T/controls.tsv" |
  shasum -a 256 -c -
cut -f1-8 "$X/costs.tsv" > "$T/recorded"
cut -f1-8 "$T/costs.tsv" > "$T/replay"
cmp "$T/recorded" "$T/replay"
bash "$X/quality.bash"
git diff --exit-code "$H"
```

Expect 43 then 56 tests in each profile, both stock probes per profile, all
13 fresh queries in either order, both budget refusals, three guards and
13/13/13 **on the combined synthetic fixture**. The 172 comparison rows pair
the PE digest with a digest of the IR or diagnostic. Only the last two
columns of `costs.tsv` vary with machine load. [Quality checks](quality.bash)
include formatting, inventory admission, pin and clearance checks, scope and
the two-phase lint driver for seven units. Inspect `$T/lint-*/driver.log`
for advisory diagnostics. The usual `make lint LLVM_CONFIG="$LLVM_CONFIG"`
stopped at its missing preset prerequisite here. No provisioning was done.

## Separate Release checkpoint, pending

Stop after the public checks unless static observation of the pinned Release
image has separate clearance and the owner has supplied an absolute `Q`
root. This section was **not run**. Under that clearance only, set `Q` to
the parent of `Release-1` and optionally `RECEIPT` to the existing private
identity receipt. Keep the slot and the same verified build roots. Never
search for the image, stage a copy or run it.

```bash
test -n "${Q:?separate clearance and absolute root required}"
export Q
python3.12 -B -Werror "$X/release.py" --cleared-release > "$T/release.jsonl"
test "$(wc -l < "$T/release.jsonl")" -eq 12
```

[The driver](release.py) checks the public pin, observer digests, revisions
and trees. It uses the [read-only identity guard](../a2-crt4/private_input.py)
before and after each child, including failed observations. It keeps the
identity constant across all children. A plain and a logged run must agree.
For each base and profile compare fresh #157, off and initializer only. The
driver requires byte agreement between #157 and off and between profiles.
Each row derives from **one** final notifying attempt. A different baseline
stop is flagged. [The reducer](evidence.py) keeps missing or incomplete
return evidence unknown. Check the first refusal and private stderr together
before naming the next independent blocker. Never pool saved sites or
substitute historical counts. Keep all paths, raw streams and receipts private.
