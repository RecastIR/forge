# Offline Q1 reproduction

Use a trusted clone with the [integration ancestry](../../compilation-units/integration/ancestry.tsv),
the historical CI.1b source, the parent and the two Q1 commits. Use physical
paths. Set `Q` to the absolute directory containing this file in the
publication checkout. Set `B` to a separate, clean checkout of the **producer**.
Use a private disposable scratch directory outside every checkout. Run the
commands sequentially, with at most two development tasks. Use one section
after common setup, then a fresh shell and scratch directory for the other.

## Common setup

Use Darwin arm64, Go 1.27.4, Python 3.12, Git, jq and gzip. The recorded
environment used macOS 26.7.3, Python 3.12.16, CMake/CTest 4.5.1 and the
already authenticated tool and dependency caches. Keep network resolution off.

```sh
set -eu
export Q B
export CAND=86b87ea4d9213d15642877f60084ea251d3ad29c
export WORKER_REV=b9b3e34d7f3163df70af11668155b84691cb4193
export PIN=d162439b4e30b2feffe8c388c75e24e6527afcff
export DOC=docs/research/compilation-units
export PUB="$B/$DOC/integration" D="$B/docs/research/tooling-architecture"
export R="$D/tool-r4" S="$D/tool-r5" L="$D/tool-r6" U="$D/tool-r6-1" P="$D/tool-r7"
export HISTORY="$P/evidence/history/historical.json"
export GOTOOLCHAIN=local GOENV=off GOWORK=off GOFLAGS='' GOEXPERIMENT=''
export GOPROXY=off GOSUMDB=off CGO_ENABLED=0 GOMAXPROCS=2 PYTHONDONTWRITEBYTECODE=1
export O=$(mktemp -d /private/tmp/q1.XXXXXX)
export OUT="$O/tool" GOCACHE="$O/cache" GOPATH="$O/gopath" GOMODCACHE="$O/empty" TMPDIR="$O/tmp"
mkdir "$GOCACHE" "$GOPATH" "$GOMODCACHE" "$TMPDIR"
cd "$B"
test "$(git rev-parse HEAD)" = "$WORKER_REV"
test "$(git rev-parse HEAD^)" = "$CAND"
test -z "$(git status --porcelain)"
test "$(go version)" = 'go version go1.27.4 darwin/arm64'
(cd "$Q" && shasum -a 256 -c SHA256SUMS)
(cd "$PUB" && shasum -a 256 -c SHA256SUMS)
```

## Reconstruct the publication

This reads the retained observations, checks cross-run agreement, replays
the trial traces, builds a private assessment from the original V.2
functions, checks raw logs and regenerates all map and qualification ledgers.
No binary from the archive is executed. `FROZEN` selects the captured Go
file lists. The Git trees, original catalog projections and checks of their
consistency with the captured reports still run.

```sh
python3.12 -B - "$Q/evidence/checks.tar.gz" "$O" <<'PY'
import sys, tarfile
with tarfile.open(sys.argv[1]) as a:
    assert len(a.getnames()) == len(set(a.getnames()))
    assert all(t.isdir() or t.isfile() for t in a)
    a.extractall(sys.argv[2], filter="data")
PY
sh "$Q/reconcile.sh"
FROZEN=1 sh "$Q/assessment.sh"
for item in bindings prospective qualification review regression; do
  cmp "$O/package/$item.json" "$Q/evidence/$item.json"
done
gzip -dc "$Q/evidence/membership.json.gz" | cmp "$O/package/membership.json" -
for item in controls omissions; do
  cmp "$Q/evidence/$item.json" "$O/checks/$item.json"
done
```

## Repeat the local checks

Use the [V.2 role table and cache instructions](../../compilation-units/integration/reproduction.md#repeat-the-local-checks),
including the [R6](../tool-r6/validation.md#reproduction) and
[R7](../tool-r7/validation.md#reproduction) comparator and fixture pins.
Keep their `MAIN` and `CURRENT` roles unchanged. In particular, the latter
is the miniature fixture checkout at `c2d0bf92e0e98f3f2ac95ba9e53e7fa93e548fc6`.
Override these checkout roles for Q1.

| Environment | Required clean Git revision |
| --- | --- |
| `BASE` | `86b87ea4d9213d15642877f60084ea251d3ad29c` |
| `LATER` | `827e96d753a96bbbc25a75735c802431c7b38947` |
| `B`, `W` and `DISPOSABLE` | Three separate checkouts at `b9b3e34d7f3163df70af11668155b84691cb4193` |

Use detached, clean linked worktrees without ignored products for `BASE`,
`W` and `DISPOSABLE`. The latter needs a space in its path. Only the
disposable checkout is for source mutation during lifecycle controls.
Use existing caches, LLVM 23.1.5, the provisioned venv with Unicorn 2.1.4,
actionlint, ShellCheck and the original Darwin Go archive with SHA-256
`91a44a2b8a716600ad94a4f143e156116620db8828086a6e3602291be9bd0bb4`.
Set `F1_RAW` for the nine [local F1 inputs](../tool-r7/f1.md#local-evidence-identities)
if available. Without them the two fresh history checks cover 88 repository
entries. The archived logs retain the full 97-entry observations.
If interrupted, preserve outstanding reservations and follow the
[sealed-session procedures](../tool-r3/README.md).

```sh
export BASE LATER W DISPOSABLE
export A="$GO_ARCHIVE" R5_STAGE=1 R4_TEST_ROSETTA=1
export CMAKE_BUILD_PARALLEL_LEVEL=2 FORGE_LINT_JOBS=2 CTEST_PARALLEL_LEVEL=1
export FORGE_STYLE_BASE="$CAND"
mkdir "$O/checks" "$OUT"
cd "$B"
sh "$PUB/history.sh" "$BASE" "$BASE" > "$O/checks/before.history.log"
(cd "$PUB" && shasum -a 256 -c SHA256SUMS) >> "$O/checks/before.history.log"
python3.12 -B "$Q/witness.py" "$BASE" > "$O/baseline.json"
(cd "$BASE" && GITHUB_OUTPUT='' python3.12 -B tests/integration/test_qualify_native_ctest.py -v) > "$O/checks/historical-trials.log" 2>&1
sh "$Q/regression.sh" baseline main
(cd "$BASE" && WORKER_REV="$CAND" python3.12 -B "$R/offline.py") > "$O/checks/baseline.offline.json"
sh "$PUB/sealed.sh" "$BASE" baseline
sh "$PUB/sealed.sh" "$W" corrected
sh -x "$PUB/tooling.sh" > "$O/checks/tooling.log" 2>&1
(cd "$W" && python3.12 -B "$S/session.py") > "$O/checks/session.log" 2>&1
jq 'del(.owner)' "$OUT/stage-session.json" > "$O/checks/stage-session.json"

sh -x "$Q/checks.sh" > "$O/checks/regression.log" 2>&1
python3.12 -B "$Q/controls.py" > "$O/checks/controls.json"
python3.12 -B -c 'import runpy,unittest,sys
sys.argv=sys.argv[1:]
suite=runpy.run_path(sys.argv[0])["BuildConfig"]
result=unittest.TextTestRunner(verbosity=2).run(suite("test_native_qualification_evidence"))
sys.exit(not result.wasSuccessful())' tests/integration/test_build.py build "$PWD" "$(command -v cmake)" "$LLVM_DIR" "$(dirname "$LLVM_CONFIG")" "$TMPDIR" ON "" Debug "Unix Makefiles" OFF "" 2
shellcheck -s sh "$Q/"*.sh
(export BUILD_ROOT="$O/quality" GOFLAGS=-p=2
 make format-check && CACHE_ONLY=1 make provision PRESET=lint && make lint) > "$O/checks/quality.log" 2>&1
sh "$PUB/history.sh" "$B" "$B" > "$O/checks/after.history.log"
(cd "$PUB" && shasum -a 256 -c SHA256SUMS) >> "$O/checks/after.history.log"
sh "$Q/reconcile.sh"
sh "$Q/assessment.sh"
```

`regression.sh` saves actual exit codes, including the two failing suites.
`attribution.py` enforces exact diagnostics and results at assessment.
Look in `$O/package` for generated maps. PIDs, scratch paths, time,
receipt hashes and sample counts can vary. Compare the reconstructed
outcomes and normalized logs. Direct controls use small sleeping or
exiting children. The sealed tooling exercises the established miniature
fixtures only. No full native, production or LLVM campaign is required.

The archive contains `checks/` excluding executable `*.entry` files, plus
`tool/{bare,live,live-guard,protected,lifecycle,reuse,stages}.json`.
Keep the filtered stage session only. Exclude raw owner capabilities,
build trees, live job roots and executables. The SHA-256 manifest covers
all regular files in this directory recursively except the manifest itself.
