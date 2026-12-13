# Offline Q1a reproduction

Use Darwin ARM64, Python 3.12.16 with the pinned build environment, LLVM 23.1.5,
CMake/CTest 4.5.1 and Go 1.27.4. Use physical absolute paths. Start from a
clone with the [Q1 prerequisites](../tool-r7-q1/reproduction.md) and the
[BUILD.1-V.2 history](../../compilation-units/integration/ancestry.tsv).
Keep every checkout separate. The published producer and its base must be
clean and free of ignored products for the sealed checks.

## Common environment

Set `Q` to this published Q1a directory in a separate checkout. The following
variables name checkouts. The campaign uses `baseline` for the Q1 producer,
`consolidated` for its parent, `main` for the comparison and `corrected` for Q1a.

| Variable | Detached checkout or clean producer |
| --- | --- |
| `B` | `9fc59a8f18ccfa56177639c173a68cb4b4faac10` |
| `BASE` | `b9b3e34d7f3163df70af11668155b84691cb4193` |
| `REVIEW` | `478aa9966a6b72d4386ff12b324983ebaa7403b6` |
| `CONS` | `86b87ea4d9213d15642877f60084ea251d3ad29c` |
| `LATER` | `827e96d753a96bbbc25a75735c802431c7b38947` |

Use a new private scratch directory for each of the two sections below.
Run sequentially or use at most two concurrent development tasks. Unset
inherited GitHub output destinations. No network resolution is needed.

```sh
set -eu
export Q B BASE REVIEW CONS LATER
export WORKER_REV=9fc59a8f18ccfa56177639c173a68cb4b4faac10
export CAND=b9b3e34d7f3163df70af11668155b84691cb4193
export PIN=d162439b4e30b2feffe8c388c75e24e6527afcff
export DOC=docs/research/compilation-units
export PUB="$B/$DOC/integration" D="$B/docs/research/tooling-architecture"
export R="$D/tool-r4" S="$D/tool-r5" L="$D/tool-r6" U="$D/tool-r6-1" P="$D/tool-r7"
export Q1="$D/tool-r7-q1" HISTORY="$P/evidence/history/historical.json"
export GOTOOLCHAIN=local GOENV=off GOWORK=off GOEXPERIMENT='' GOFLAGS=''
export GOPROXY=off GOSUMDB=off CGO_ENABLED=0 GOMAXPROCS=2 PYTHONDONTWRITEBYTECODE=1 GITHUB_OUTPUT=''
export O=$(mktemp -d /private/tmp/forge-q1a.XXXXXX)
export OUT="$O/tool" GOCACHE="$O/cache" GOPATH="$O/gopath" GOMODCACHE="$O/empty" TMPDIR="$O/tmp"
mkdir "$GOCACHE" "$GOPATH" "$GOMODCACHE" "$TMPDIR"
cd "$B"
test "$(git rev-parse HEAD)" = "$WORKER_REV"
test "$(git rev-parse HEAD^)" = "$(git -C "$REVIEW" rev-parse HEAD)"
test -z "$(git status --porcelain)"
test "$(go version)" = 'go version go1.27.4 darwin/arm64'
(cd "$Q" && shasum -a 256 -c SHA256SUMS)
(cd "$Q1" && shasum -a 256 -c SHA256SUMS)
(cd "$PUB" && shasum -a 256 -c SHA256SUMS)
```

## Reconstruct the retained results

This replays the baseline witnesses, verifies the two fresh miniature traces
with the correct generations and reads the retained original v2 receipt.
It recomputes source hashes, catalog projections, validator identities and
normalized assertion comparisons using the recorded compiler file lists.
Only code from the pinned checkouts and published review scripts runs.

```sh
python3.12 -B - "$Q/evidence/checks.tar.gz" "$O" <<'PY'
import sys, tarfile
with tarfile.open(sys.argv[1]) as archive:
    assert len(archive.getnames()) == len(set(archive.getnames()))
    assert all(t.isdir() or t.isfile() for t in archive)
    archive.extractall(sys.argv[2], filter="data")
PY
FROZEN=1 sh "$Q/verify.sh"
for item in bindings prospective qualification review regression; do
  cmp "$O/package/$item.json" "$Q/evidence/$item.json"
done
gzip -dc "$Q/evidence/membership.json.gz" | cmp "$O/package/membership.json" -
for item in baseline f1-omissions storage v2-replay v3-replay; do
  cmp "$O/checks/$item.json" "$Q/evidence/$item.json"
done
```

The fresh miniature records include the original absolute paths needed to
rebuild each binding. The fixture loader uses them only for the path digest
and command. It reads the trace from the extracted evidence directory.
The prior Q1 miniature has only summary fields, owner events and a trace digest.

## Repeat the campaign

Set the [offline cache and comparator roles](../../compilation-units/integration/reproduction.md#repeat-the-local-checks)
as for Q1. Keep `MAIN` and the miniature `CURRENT` pin unchanged. Use two
additional detached worktrees `W` and `DISPOSABLE` at `WORKER_REV`. Give the
latter a path containing a space. Only that disposable checkout is subject to
lifecycle edits. Preserve unresolved locks or reservations on interruption.
Use the cached Go archive with SHA-256
`91a44a2b8a716600ad94a4f143e156116620db8828086a6e3602291be9bd0bb4`.
Set `F1_RAW` to the [nine local R7 observations](../tool-r7/f1.md#local-evidence-identities)
when available. Their absence reduces fresh history checks from 119 to 110.

```sh
export W DISPOSABLE A="$GO_ARCHIVE" R5_STAGE=1 R4_TEST_ROSETTA=1
export CMAKE_BUILD_PARALLEL_LEVEL=2 FORGE_LINT_JOBS=2 CTEST_PARALLEL_LEVEL=1 FORGE_STYLE_BASE="$CAND"
mkdir "$O/checks" "$OUT"
sh "$Q/baseline.sh" > "$O/baseline.log"
(
 export GOMAXPROCS=1
 sh "$PUB/sealed.sh" "$W" corrected
 sh -x "$PUB/tooling.sh" > "$O/checks/tooling.log" 2>&1
 (cd "$W" && python3.12 -B "$S/session.py") > "$O/checks/session.log" 2>&1
 jq 'del(.owner)' "$OUT/stage-session.json" > "$O/checks/stage-session.json"
)
sh -x "$Q/checks.sh" > "$O/checks/regression.log" 2>&1
(cd "$BASE" && python3.12 -B "$Q/capture.py" capture) > "$O/checks/v2-replay.json"
python3.12 -B "$Q/capture.py" capture > "$O/checks/v3-replay.json"
python3.12 -B "$Q/storage.py" > "$O/checks/storage.json"
shellcheck -s sh "$Q/"*.sh
sh "$PUB/history.sh" "$B" "$B" > "$O/checks/after.history.log"
(cd "$PUB" && shasum -a 256 -c SHA256SUMS) >> "$O/checks/after.history.log"
(cd "$Q1" && shasum -a 256 -c SHA256SUMS) >> "$O/checks/after.history.log"
sh "$Q/verify.sh"
```

The original witnesses ran before correction. To repeat them independently,
use `(cd "$REVIEW" && python3.12 -B "$Q/witness.py")`. The omission ledger
names each isolated test and expected assertion. Run `python3.12 -B "$Q/omissions.py"`
from `B` or append a zero-based index and `intact` or `altered`. The harness
intercepts signal calls. A setup error or timeout fails the harness.

For the additional `q1-readback.log` check, use a fresh shell with `B` set
to the Q1 producer and `Q` set to the original Q1 publication directory.
Run the [Q1 common setup and reconstruction](../tool-r7-q1/reproduction.md#reconstruct-the-publication)
verbatim. This verifies the original maps and archived dispositions with v2.

The two inherited failing suites retain their nonzero exit files.
`attribution.py` requires exact failure details. Compare fresh outcomes.
Times, paths, PIDs, file sizes and scheduling-dependent sample counts vary.
The public archive includes `checks/` excluding executable entry scripts and
only `tool/{bare,protected,stages,live,live-guard,reuse,lifecycle}.json`.
It excludes jobs, session capabilities, worker programs, fixture trees and caches.
