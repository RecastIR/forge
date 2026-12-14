# Offline reproduction

Use native Darwin ARM64, Python 3.12.16 with the pinned test dependencies,
LLVM 23.1.5, CMake/CTest and Go 1.27.4. Use only prepared offline caches.
The [Q1a setup](../tool-r7-q1a/reproduction.md#common-environment) and
[BUILD integration prerequisites](../../compilation-units/integration/reproduction.md#repeat-the-local-checks)
describe the comparator checkouts, private scratch and environment for
`MAIN`, `R2`, `I`, `M`, `H`, `C`, `R5`, `CURRENT`, `ACCEPTED`,
`GO_ARCHIVE`, `FIXTURES`, `VIRTUAL_ENV`, `LLVM_CONFIG`, `LLVM_DIR`,
`CONAN_HOME` and `R1_CACHE`. Keep the prior F1 raw directory when available.
The nine archived local F1 entries were present here. The historical diagnostic
need not be fetched to replay the ZIP.

Set `Q` to this directory in the publication checkout, `B` to a separate
clean measured checkout, `BASE` to the clean consolidated candidate and
`LATER` to the exact main comparator below. Use physical absolute paths,
including for TMPDIR. Keep any unrelated edits in their original worktrees.
Use detached worktrees at the measured revision for `W` and `DISPOSABLE`.
The latter must have a space in its path. Only that private tree receives
lifecycle edits. Preserve any interrupted claims. Never run these controls
inside a personal or production build tree.

```sh
set -eu
export Q B BASE LATER W DISPOSABLE
export CAND=d2b5e9850d423aacb5df9c34719a29a76c9d3e6c
export WORKER_REV=93cb27253d81787677b48e06f60c4bf9cf6ea442
export PIN=d162439b4e30b2feffe8c388c75e24e6527afcff
export DOC=docs/research/compilation-units
export PUB="$B/$DOC/integration" D="$B/docs/research/tooling-architecture"
export R="$D/tool-r4" S="$D/tool-r5" L="$D/tool-r6" U="$D/tool-r6-1" P="$D/tool-r7"
export Q1="$D/tool-r7-q1" Q1A="$D/tool-r7-q1a" HISTORY="$P/evidence/history/historical.json"
export GOTOOLCHAIN=local GOENV=off GOWORK=off GOEXPERIMENT='' GOFLAGS=''
export GOPROXY=off GOSUMDB=off CGO_ENABLED=0 GOMAXPROCS=1
export PYTHONDONTWRITEBYTECODE=1 GITHUB_OUTPUT='' GITHUB_STEP_SUMMARY=''
export O=$(mktemp -d /private/tmp/forge-q2.XXXXXX)
export OUT="$O/tool" GOCACHE="$O/cache" GOPATH="$O/gopath" GOMODCACHE="$O/empty" TMPDIR="$O/tmp"
mkdir "$GOCACHE" "$GOPATH" "$GOMODCACHE" "$TMPDIR"
export FORGE_STYLE_BASE="$CAND" CMAKE_BUILD_PARALLEL_LEVEL=2 FORGE_LINT_JOBS=2 CTEST_PARALLEL_LEVEL=1
cd "$B"
test "$(git rev-parse HEAD)" = "$WORKER_REV"
test "$(git rev-parse HEAD^^)" = "$CAND"
test "$(git -C "$BASE" rev-parse HEAD)" = "$CAND"
test "$(git -C "$LATER" rev-parse HEAD)" = 827e96d753a96bbbc25a75735c802431c7b38947
test "$(go version)" = 'go version go1.27.4 darwin/arm64'
(cd "$Q" && shasum -a 256 -c SHA256SUMS)
```

## Verify published evidence without executing workloads

The check archive contains ordinary files only. It excludes launcher entries,
live capabilities, private job directories, binaries, caches and raw session
records. The retained stage-session projection removes the owner field.
Extract only the verified public files into empty scratch.

```sh
python3.12 -B - "$Q/evidence/checks.tar.gz" "$O" <<'PY'
import sys, tarfile
with tarfile.open(sys.argv[1]) as archive:
    assert len(archive.getnames()) == len(set(archive.getnames()))
    assert all(m.isfile() and m.name.startswith(("checks/", "tool/")) for m in archive)
    archive.extractall(sys.argv[2], filter="data")
PY
FROZEN=1 sh "$Q/verify.sh"
for name in bindings.json prospective.json qualification.json regression.json membership.json.gz review.json
do
  cmp "$O/package/$name" "$Q/evidence/$name"
done
python3.12 -B "$Q/history.py" | cmp "$O/checks/history.json" -
```

The assessment uses the accepted integration Go functions with this bundle's
entry point. It expands the actual guard, compares both sealed source maps,
hashes compiled input lists per target and independently rebuilds each active
observation from the catalog. It then verifies the older assertion ledger
and all selected sets, including the supplemental test outside the measured
tree. `FROZEN=1` uses recorded compiler lists. No activation is performed.

## Fresh local controls

Start with fresh scratch from the common setup. The measurements used at most
two concurrent development tasks. These steps can run sequentially. The baseline
witness preceded implementation and was repeated at the same detached base.
Compare outcomes rather than the number of deadline-loop samples.

```sh
mkdir "$O/checks" "$OUT"
export A="$GO_ARCHIVE" R5_STAGE=1 R4_TEST_ROSETTA=1
(cd "$BASE" && python3.12 -B "$Q/witness.py") > "$O/before.json"
sh "$PUB/history.sh" "$BASE" "$BASE" > "$O/checks/before.history.log"
for dir in "$Q1" "$Q1A" "$PUB"
do
  (cd "$dir" && shasum -a 256 -c SHA256SUMS) >> "$O/checks/before.history.log"
done
sh "$Q1/regression.sh" baseline main
(cd "$BASE" && WORKER_REV="$CAND" python3.12 -B "$R/offline.py") > "$O/checks/baseline.offline.json"
sh "$PUB/sealed.sh" "$BASE" baseline
B="$DISPOSABLE" sh "$Q1/regression.sh" corrected
sh "$PUB/sealed.sh" "$W" corrected
sh "$PUB/tooling.sh" > "$O/tooling.log" 2>&1
(cd "$W" && python3.12 -B "$S/session.py") > "$O/session.log" 2>&1
jq 'del(.owner)' "$OUT/stage-session.json" > "$O/checks/stage-session.json"
sh "$Q/check.sh"
python3.12 -B "$Q/history.py" > "$O/checks/history.json"
python3.12 -B "$Q/observations.py" > "$O/checks/observations.json"
python3.12 -B "$Q/authority.py" > "$O/checks/authority.json"
python3.12 -B "$Q/omissions.py" > "$O/checks/omissions.json"
sh "$Q/quality.sh" > "$O/checks/extra.log" 2>&1
shellcheck -s sh "$Q/"*.sh
(
  export BUILD_ROOT="$O/quality" CMAKE_BUILD_PARALLEL_LEVEL=1 FORGE_LINT_JOBS=1
  make format-check
  CACHE_ONLY=1 make provision PRESET=lint
  make lint
) > "$O/checks/quality.log" 2>&1
```

[check.sh](check.sh) lists each focused Python command and the actionlint,
shell and whitespace checks. [quality.sh](quality.sh) includes the Go and
native build policy commands. The format and lint run used the same unchanged
C++ source tree during implementation. The later Python-only corrections
received fresh runner, qualification, sealed tooling and source checks.
[omissions.py](omissions.py) accepts a zero-based index and `intact` or
`altered` to replay one entry. Use only the synthetic harness for these changes.

For comparison of the additional A1.2 synthetic test use the publication copy
with the current differential modules. Both invocations have expected exit 1.
The check compares the exact failure including line and diagnostic.

```sh
script=docs/research/application-workloads/a1-2/test_adler.py
(cd "$BASE" && python3.12 -B "$script" -v) > "$O/checks/adler.base.log" 2>&1 || test "$?" = 1
(cd "$Q/../../../.." && python3.12 -B "$script" -v) > "$O/checks/adler.final.log" 2>&1 || test "$?" = 1
```

Run real Linux membership **only** via [linux.sh](linux.sh) in the private
fixture-only PID namespace, using the existing immutable local ARM64 image.
Use a clean publication copy for the mounted tree. No downloads, network,
privilege grants, host procfs or host PID namespace. The second pass supplies
injected membership. Neither pass runs the product. If the private fixture
environment is unavailable, mark real Linux membership outstanding.

```sh
(
  cd "$Q/../../../.."
  sh "$Q/linux.sh" > "$O/checks/linux.log" 2>&1
  echo 0 > "$O/checks/linux.log.exit"
  image=sha256:7dd1a6bbb87704066bcc2b7dfdbe047334e205685bf35d1e76dcec8488a4a5aa
  docker run --init --rm --pull=never --platform=linux/arm64 --network=none --read-only --cap-drop=ALL \
    --tmpfs /tmp:rw,exec,nosuid,nodev -v "$PWD:/checkout:ro" -w /checkout/tests/differential "$image" \
    python -B -m unittest -v test_retirement test_differential.NativeTests test_campaign.BatchAccounting \
    > "$O/checks/linux-injected.log" 2>&1
)
sh "$PUB/history.sh" "$B" "$B" > "$O/checks/after.history.log"
for dir in "$Q1" "$Q1A" "$PUB"
do
  (cd "$dir" && shasum -a 256 -c SHA256SUMS) >> "$O/checks/after.history.log"
done
sh "$Q/verify.sh"
```

Fresh process IDs, sizes, counters, timestamps, paths, local compiler timings
and archive compression can differ. The exact publication digest is for
the published observations. `package.py` is a publication helper. Run it
only against a new copy of the bundle to avoid replacing retained evidence.
No invocation above authorizes a hosted workflow or a qualification run.
