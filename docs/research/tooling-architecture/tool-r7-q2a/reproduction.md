# Offline reproduction

Use Darwin ARM64 and the pinned offline Python 3.12.16 environment with
Unicorn, Go 1.27.4, LLVM 23.1.5, CMake, CTest, Conan cache and local fixtures
from the [Q2 setup](../tool-r7-q2/reproduction.md) and its linked BUILD
instructions. Keep the pre-existing review inputs, including the nine F1
entries. The commands below run sequentially. The measurement used at most
two concurrent development tasks. Keep live jobs and private scratch out of
the evidence directory.

Use physical paths in separate clean checkouts. Set `Q` to this publication
directory, `B` to the measured Q2a checkout, `REVIEW` to the reviewed Q2
publication, `BASE` to its measured producer and `LATER` to the main
comparator. For live tooling use two clean detached checkouts of Q2a at
`W` and `DISPOSABLE`. The latter path must contain a space. Preserve
interrupted claims. Never reuse developer builds for these controls.

```sh
set -eu
export Q B REVIEW BASE LATER W DISPOSABLE
export CAND=93cb27253d81787677b48e06f60c4bf9cf6ea442
export WORKER_REV=6aa3e561faf259dd6cd56a8614bec52921e1a957
export PIN=d162439b4e30b2feffe8c388c75e24e6527afcff
export DOC=docs/research/compilation-units
export PUB="$B/$DOC/integration" D="$B/docs/research/tooling-architecture"
export R="$D/tool-r4" S="$D/tool-r5" L="$D/tool-r6" U="$D/tool-r6-1" P="$D/tool-r7"
export Q1="$D/tool-r7-q1" Q1A="$D/tool-r7-q1a" HISTORY="$P/evidence/history/historical.json"
export OLD="$D/tool-r7-q2"
export GOTOOLCHAIN=local GOENV=off GOWORK=off GOEXPERIMENT='' GOFLAGS=''
export GOPROXY=off GOSUMDB=off CGO_ENABLED=0 GOMAXPROCS=1
export PYTHONDONTWRITEBYTECODE=1 GITHUB_OUTPUT='' GITHUB_STEP_SUMMARY=''
export O=$(mktemp -d /private/tmp/forge-q2a.XXXXXX)
export OUT="$O/tool" GOCACHE="$O/cache" GOPATH="$O/gopath" GOMODCACHE="$O/empty" TMPDIR="$O/tmp"
mkdir "$GOCACHE" "$GOPATH" "$GOMODCACHE" "$TMPDIR"
export FORGE_STYLE_BASE="$CAND" CMAKE_BUILD_PARALLEL_LEVEL=2 FORGE_LINT_JOBS=2 CTEST_PARALLEL_LEVEL=1
cd "$B"
test "$(git rev-parse HEAD)" = "$WORKER_REV"
test "$(git -C "$BASE" rev-parse HEAD)" = "$CAND"
test "$(git -C "$REVIEW" rev-parse HEAD)" = 87512e6b51cfef37b411faffb41148d443f8e1ff
test "$(git -C "$LATER" rev-parse HEAD)" = 827e96d753a96bbbc25a75735c802431c7b38947
test "$(git rev-parse "$CAND~2")" = d2b5e9850d423aacb5df9c34719a29a76c9d3e6c
(cd "$Q" && shasum -a 256 -c SHA256SUMS)
```

## Frozen replay

[The public archive](evidence/checks.tar.gz) excludes private jobs, entry
scripts, binaries and raw owner capabilities. Use an empty scratch directory.
The verifier reopens historical archives, uses the pinned Q2 reader in its
original checkout, replays new traces, validates the matrix and rebuilds
the six public projections with the original integration functions.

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
```

## Fresh isolated controls

Start with the common setup and new scratch again. The baseline witness and
integrity checks preceded implementation. The quality run used the same
C++ sources during development. The final producer received the recorded
regression, source, owner and sealed checks. For A1.2 reuse the original
synthetic failure log from the checked Q2 archive. This step runs no A1.2
code. The retained baseline log was observed in the reviewed checkout.

```sh
mkdir "$O/checks" "$OUT"
export A="$GO_ARCHIVE" R5_STAGE=1 R4_TEST_ROSETTA=1
check_history() {
  sh "$PUB/history.sh" "$B" "$B"
  for dir in "$Q1" "$Q1A" "$PUB" "$OLD"
  do
    (cd "$dir" && shasum -a 256 -c SHA256SUMS)
  done
}
check_history > "$O/checks/before.history.log"
(cd "$REVIEW" && python3.12 -B "$Q/witness.py") > "$O/checks/witness.json"
python3.12 -B "$OLD/history.py" > "$O/checks/history.json"
tar -xOf "$OLD/evidence/checks.tar.gz" checks/adler.final.log > "$O/checks/adler.base.log"
python3.12 -B "$Q/preflight.py" > "$O/checks/preflight.json"
sh "$Q1/regression.sh" baseline main
(cd "$BASE" && WORKER_REV="$CAND" python3.12 -B "$R/offline.py") > "$O/checks/baseline.offline.json"
sh "$PUB/sealed.sh" "$BASE" baseline
sh "$Q1/regression.sh" corrected
sh "$PUB/sealed.sh" "$W" corrected
sh "$PUB/tooling.sh" > "$O/tooling.log" 2>&1
(cd "$W" && python3.12 -B "$S/session.py") > "$O/session.log" 2>&1
jq 'del(.owner)' "$OUT/stage-session.json" > "$O/checks/stage-session.json"
sh "$OLD/check.sh"
for name in test_invocation test_quarantine
do
  python3.12 -B "tests/differential/$name.py" -v > "$O/checks/$name.log" 2>&1
  echo 0 > "$O/checks/$name.log.exit"
done
python3.12 -B "$Q/omissions.py" > "$O/checks/omissions.json"
python3.12 -B "$OLD/authority.py" > "$O/checks/authority.json"
python3.12 -B "$Q/graph.py" > "$O/checks/graph.json"
python3.12 -B "$Q/observations.py" > "$O/checks/observations.json"
sh "$OLD/quality.sh" > "$O/checks/extra.log" 2>&1
shellcheck -s sh "$Q/verify.sh"
(
  export BUILD_ROOT="$O/quality" CMAKE_BUILD_PARALLEL_LEVEL=1 FORGE_LINT_JOBS=1
  make format-check
  CACHE_ONLY=1 make provision PRESET=lint
  make lint
) > "$O/checks/quality.log" 2>&1
```

[The omission driver](omissions.py) accepts a zero-based index and
`intact` or `altered` for one isolated control. Use the private Linux
fixture namespace only for real Linux membership. The second pass uses
injected membership. The image is local, read-only and network-disabled.
If it is unavailable leave the isolated obligation open.

```sh
sh "$OLD/linux.sh" > "$O/checks/linux.log" 2>&1
echo 0 > "$O/checks/linux.log.exit"
image=sha256:7dd1a6bbb87704066bcc2b7dfdbe047334e205685bf35d1e76dcec8488a4a5aa
docker run --init --rm --pull=never --platform=linux/arm64 --network=none --read-only --cap-drop=ALL \
    --tmpfs /tmp:rw,exec,nosuid,nodev -v "$PWD:/checkout:ro" -w /checkout/tests/differential "$image" \
    python -B -m unittest -v test_retirement test_differential.NativeTests test_campaign.BatchAccounting \
    test_invocation test_quarantine > "$O/checks/linux-injected.log" 2>&1
echo 0 > "$O/checks/linux-injected.log.exit"
check_history > "$O/checks/after.history.log"
sh "$Q/verify.sh"
```

Fresh process IDs, attempt nonces, path names, timings, samples and archive
compression can vary. The published checksums cover this recorded run.
[package.py](package.py) copies the six projections and selected public
observations into a new publication copy with an empty evidence directory.
Never overwrite retained evidence. No command schedules hosted work or
authorizes native qualification.
