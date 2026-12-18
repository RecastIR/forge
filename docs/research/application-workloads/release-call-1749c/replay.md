# Reproduce the Release memory-call study

[Decision and scope](README.md) · [Public audit](audit.txt) ·
[Controls](synthetic.txt) · [Observation receipts](checkpoint.txt)

Run the public blocks in order with Bash at the repository root and
`LLVM_CONFIG` pointing to the existing LLVM 23.1.5 toolchain. Local runs
used arm64 macOS 26.7.3, Apple Clang 21, SDK 27.3, CMake 4.5.1 and Python
3.12.16. Use one exclusive Mac slot, coordinate with #156, check for
other Forge work before each batch and keep scratch private. Stop on
contention, drift, timeout, instrumentation failure or disagreement.
The first three blocks use only versioned public inputs and synthetic
PEs. No provisioning, hosted work, guest execution or product build.

## Public inputs and focused builds

```bash
set -euo pipefail
umask 077
ulimit -c 0
unset PYTHONOPTIMIZE
export GIT_NO_LAZY_FETCH=1 PYTHONDONTWRITEBYTECODE=1
export CMAKE_BUILD_PARALLEL_LEVEL=1 FORGE_LINT_JOBS=1 OMP_NUM_THREADS=1
export ASAN_OPTIONS=halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
export BASE=2884f0da361943aca0b51c1004eddfbb39d00ee7
export FORGE_STYLE_BASE="$BASE" R="$PWD" A=docs/research/application-workloads
export D="$R/$A/release-call-1749c"
git merge-base --is-ancestor "$BASE" HEAD
test "$(git rev-parse "$BASE^{tree}")" = ab01a3197cbb67d6c754c8dd34901289572b54d8
git diff --exit-code "$BASE" -- compiler runtime tests tools cli cmake .github
git diff --exit-code d628e06b "$BASE" -- compiler runtime
test "$(grep -c -- --require-qualified .github/workflows/ci.yml | tr -d ' ')" = 24
git diff --check "$BASE"
test "$("$LLVM_CONFIG" --version)" = 23.1.5
export L=$("$LLVM_CONFIG" --bindir)
export CXX=$(xcrun --sdk macosx --find clang++)
export SDKROOT=$(xcrun --sdk macosx --show-sdk-path)
export MACOSX_DEPLOYMENT_TARGET=$(sw_vers -productVersion | cut -d. -f1-2)
mkdir -p "$R/build/tmp"
T=$(mktemp -d "$R/build/tmp/release-call-XXXXXXXX")
export T TMPDIR="$T"
cat > "$T/measure.py" <<'PY'
import resource,subprocess,time,sys
t=time.monotonic()
p=subprocess.run(sys.argv[1:])
print("exit",p.returncode,"wall",round(time.monotonic()-t,5),"rss",resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
sys.exit(p.returncode)
PY
```

Use the [#157 build instructions](../a2-rec5-release/replay.md) for
the existing 40-test contract. Link [one observer](observe.cpp) against
the same compiler objects per profile. Only the observer's translation
unit replaces the unit-test entry point. One compiler at a time, one
link thread and one ThinLTO job.

```bash
sed -n '/^sed -n .*focus\.bash/,/^echo "40501d9/p' "$A/a2-rec5-release/replay.md" > "$T/extract.bash"
bash "$T/extract.bash"
for profile in focus san; do
  python3.12 -B "$T/measure.py" bash "$T/focus.bash" "$profile" > "$T/build-$profile.log" 2>&1 || { tail -8 "$T/build-$profile.log";exit 1; }
  tail -2 "$T/build-$profile.log"
  "$L/opt" -passes=verify -disable-output "$T/$profile/native-abi.ll"
  python3.12 -B "$T/measure.py" python3.12 -B -Werror tests/integration/test_local_call.py "$T/$profile/out/contract" "$L/llvm-mc" "$L/lld-link" "$L/llvm-dlltool" -v > "$T/test-$profile.log" 2>&1 || { tail -28 "$T/test-$profile.log";exit 1; }
  tail -5 "$T/test-$profile.log"
done
cat > "$T/link.bash" <<'BASH'
set -euo pipefail
(
  script=$D/observe.cpp
  mode=$1
  D="$T/$mode"
  export TMPDIR="$D/tmp"
  sed -n '/^core=(/,/^objs=()/p' "$T/focus.bash" > "$D/flags.bash"
  source "$D/flags.bash"
  for unit in "${core[@]}" "${ir[@]}"; do objs+=("$D/obj/${unit##*/}.o"); done
  "$CXX" "${flags[@]}" "${san[@]}" -c "$script" -o "$D/obj/observe.o"
  sed -n '/^libs=(/,$p' "$T/focus.bash" | sed 's/contract/observe/g' > "$D/link.bash"
  source "$D/link.bash"
)
BASH
for mode in focus san; do
  python3.12 -B "$T/measure.py" bash "$T/link.bash" "$mode"
done
```

## Cross-checks

[The audit](audit.py) verifies the pinned A2.1 archive, three Release
build hashes, the [#157 ledger](../a2-rec5-release/ledger.txt), both bases'
ordered switch hashes and the earlier survey's instruction boundaries.
It rejects six mutations in memory. It also reconstructs the complete
observer stdout hashes using the public predecessor lists and the first
five header lines per base in [the receipts](checkpoint.txt). This
checks the graph against the captured stream. The header values
themselves are inputs to this comparison.

[The controls](synthetic.py) reuse
the [existing fixture](../../../../tests/fixtures/executable-local-call.s)
and assembler driver. Their observers expect recovery to refuse the
memory form. The observer returns zero only after verifying the expected
failure and completing the requested inspection.

```bash
python3.12 -B -Werror "$D/audit.py" > "$T/audit.txt"
python3.12 -B -O -Werror "$D/audit.py" > "$T/audit-opt.txt"
cmp "$T/audit.txt" "$T/audit-opt.txt"
for mode in focus san; do
  python3.12 -B -Werror "$D/synthetic.py" "$mode" > "$T/$mode.txt"
  python3.12 -B -O -Werror "$D/synthetic.py" "$mode" > "$T/$mode-opt.txt"
  cmp "$T/$mode.txt" "$T/$mode-opt.txt"
done
cmp "$T/focus.txt" "$T/san.txt"
cmp "$T/audit.txt" "$D/audit.txt"
cmp "$T/focus.txt" "$D/synthetic.txt"
make format-check LLVM_CONFIG="$LLVM_CONFIG"
"$L/clang-format" --dry-run --Werror "$D/observe.cpp"
(
"$L/clang-tidy" --verify-config "--config-file=$R/.clang-tidy"
(
  script="$D/observe.cpp"
  mode=focus
  D="$T/$mode"
  source "$D/flags.bash"
  "$L/clang-tidy" "$script" -- "${flags[@]}" "${san[@]}" -isysroot "$SDKROOT"
)
) >"$T/tidy.log" 2>&1 || { tail -8 "$T/tidy.log";exit 1; }
if grep -E 'observe.cpp:.*(warning:|error:)' "$T/tidy.log"; then exit 1; fi
grep -c ': warning:' "$T/tidy.log" || true
grep ': warning:' "$T/tidy.log" | cut -d: -f1 | sed 's,.*/,,' | sort | uniq -c
```

## Private observation, separate clearance required

Use only the [pinned Release executable][pin], 483,138 bytes, SHA-256
`3eb8645c604d237ea41fe2b674798933a2b6ad5c599e8ac3cf2df648601365ca`.
Keep `Q` and `RECEIPT` private. As in [#157](../a2-rec5-release/observe.py),
they locate the input root and prior Release identity receipt. These
commands grant no permission. During this study the Mac slot was locked
and monitored through the four serial checks. The monitor saw no
competing process or #156 activity in 21 samples. Process sampling can
miss a short job between checks.

[The driver](checkpoint.py) checks the prior device, inode, size, mtime,
base and entry. It checks the [full identity and digest][check] before
and after each observer, including failure paths. It separately decodes
the signed operand, file qword, import locations and final exception
record from the pinned bytes. The host observer has 30 seconds. It
receives only the input path and guest base. No executable, disassembly,
raw pointer bytes, paths or private receipts are published.

```bash
for mode in focus san; do
  (cd "$T/$mode" && shasum -a 256 out/observe > observer.sha256)
  for base in 0x140000000 0x143210000; do
    python3.12 -B -Werror "$D/checkpoint.py" "$mode" "$base" \
      > "$T/$mode-$base.txt" 2> "$T/$mode-$base.time"
    cmp "$T/focus-$base.txt" "$T/$mode-$base.txt"
  done
done
{
  for base in 0x140000000 0x143210000; do
    cat "$T/focus-$base.txt"
    echo
  done
  echo 'profile base wall_s peak_rss_bytes observer_stdout_sha256'
  for mode in focus san; do
    for base in 0x140000000 0x143210000; do cat "$T/$mode-$base.time"; done
  done
} > "$T/checkpoint.txt"
awk '$1=="focus" || $1=="san" {print $1,$2,$5;next} {print}' "$T/checkpoint.txt" > "$T/observed"
awk '$1=="focus" || $1=="san" {print $1,$2,$5;next} {print}' "$D/checkpoint.txt" > "$T/expected"
cmp "$T/expected" "$T/observed"
```

The fingerprint sorts the reverse graph by destination and then source,
retains repeated entries and includes the function entry with no predecessors.
It compares all positions reached by walking back from the failed CALL
in the partitioned caller. Full observer stdout hashes also preserve
the emission order. The final comparison ignores timing and RSS only.

## Results and costs

| Local check | Ordinary | ASan + UBSan |
| --- | ---: | ---: |
| Focused contract build | 41.95726 s / 651,460,608 B | 47.48900 s / 758,661,120 B |
| Native ABI IR verification | passed | passed |
| [Integration tests][tests] | 40/40 in 13.84557 s | 40/40 in 21.75444 s |
| Final observer build | 1.40594 s / 403,292,160 B | 1.56458 s / 505,282,560 B |
| Private observers at two bases | 0.070–0.072 s | 0.197–0.199 s |

Wall times use the monotonic clock. Peak RSS is macOS
`RUSAGE_CHILDREN.ru_maxrss`, a high-water mark. Each private
driver launches one child. The public audit and controls, normal Python
and `-O` across both profiles, matched in 6.56676 s with peak child RSS
64,552,960 B. Build and observer costs include the research harness.
They do not predict production costs of a future recovery rule.

A clean replay of the public blocks in fresh scratch also passed both
40-test suites and the quality checks in 160.82032 s. Xcode reported
an event-stream and cache-path fallback during tool discovery. The
subsequent addition of public stdout reconstruction changed only the
offline audit and its two new output rows. The final public checks
above include this comparison. No private run was repeated for it.

## Self-review

* Reviewed the diff against #157, cross-checked the three PE readers,
  confirmed identical production sources to the original observed
  revision and kept all changes under `docs/`. The probe consults
  `onFailure` synchronously and never changes discovery. The register
  control and the direct B control establish separate positive cases.
  First-trip counts deliberately omit loop arrivals and cannot authorize
  an edge. No independent code review is claimed.
* Formatting, focused clang-tidy configuration and source checks passed.
  The initial tidy run prompted explicit optional checks and separation
  of convertible arguments. The final observer has no reported warnings.
  The configured header filter showed 51 advisories in unchanged
  headers. Focused compilation also reported the existing signedness
  warning at `operands.cpp:179`. No suppression or baseline change.
* Study only. No form or semantic expansion, qualification or change to
  the 24 existing CPU-D9 selections. A future memory-to-guest CALL would
  need [form review][cpu], both bases, positive and revoked proofs,
  optimized and unoptimized fault-order checks including a high-bit-only
  target change, terminal and normal returns, and the required independent
  execution evidence before support could be claimed. No full build,
  repository-wide lint or sanitizer suite, differential, runtime, guest,
  Windows, Unicorn, hosted or qualification run was performed.
* #129 and #133 remain frozen outside the build. #155 and #156 were
  independent. TOOL and Darwin remain postponed, #112 suspended and
  #132 failed, incomplete and **UNCONFIRMED**. All quarantines remain.

## Memory and Resource Safety

The analyzed image owns the snapshot, sections and binding index. The
entry owns its relocation index. The callback borrows them and the
group's steps until it returns. It checks optional fields and mapped
lengths before use and reads the rebased qword only from a complete
eight-byte prefix. Local containers own numeric RVAs. No borrowed pointer
survives the callback, including on errors. Synthetic missing relocations
and interior targets exercise the exception paths.

Python closes the pinned input and archive members with context managers.
The fixture owns its temporary directory and cleans it on failure. Each
native observer is a separate child with a timeout. ASan and UBSan covered
the focused host compiler objects, contract and observer. The tests
exercised parsing, analysis, recovery and static IR generation. The
private runs exercised parsing, recovery and metadata inspection only.
Prebuilt LLVM, system libraries and Python were outside instrumentation.
No generated guest body or runtime service ran.

[pin]: ../../../../tests/differential/workloads/qrencode/images.json
[check]: ../a2-crt4/private_input.py
[tests]: ../../../../tests/integration/test_local_call.py
[cpu]: ../../../instruction-qualification.md
