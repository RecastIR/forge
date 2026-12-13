# Offline reproduction

Use the trusted repository with the full [ancestry](ancestry.tsv) and
historical objects, including the later main commit `827e96d753a96bbbc25a75735c802431c7b38947`. Use physical absolute paths, a private scratch directory
and at most two concurrent tasks. These commands run locally. Do not dispatch
a workflow or execute a binary from an archive.

## Common setup

Run on Darwin ARM64 with the authenticated Go 1.27.4 driver first on PATH,
Git, Python 3.12 and jq. The measured host used macOS 26.7.3, Python 3.12.16
and Unicorn 2.1.4. Export `PUB` as the absolute directory containing this
file, `B` as a separate clean checkout of the combined producer and `STAND`
as a clean checkout of `9d714ca5143b59d6401995bb652bb3b427136dd6`. Do not
use the later evidence commit for `B`. Choose **one** sequence below after
setup. Start a fresh shell and scratch directory for a second sequence.

```sh
set -eu
export DOC=docs/research/compilation-units
export WORKER_REV=935fdc641b03f3afeccabfa1ceb7d7275a1bf589
export GOTOOLCHAIN=local GOENV=off GOWORK=off GOFLAGS= GOEXPERIMENT=
export GOPROXY=off GOSUMDB=off CGO_ENABLED=0 GOMAXPROCS=2 PYTHONDONTWRITEBYTECODE=1
test "$(go version)" = 'go version go1.27.4 darwin/arm64'
test "$(git -C "$B" rev-parse HEAD)" = "$WORKER_REV"
(cd "$PUB" && shasum -a 256 -c SHA256SUMS)
export O=$(mktemp -d /private/tmp/build-v2.XXXXXX)
export OUT="$O/tool" GOCACHE="$O/cache" GOPATH="$O/gopath" GOMODCACHE="$O/empty" TMPDIR="$O/tmp"
mkdir "$O/package" "$GOCACHE" "$GOPATH" "$GOMODCACHE" "$TMPDIR"
cp "$PUB"/*.go "$PUB"/*.go.txt "$PUB"/*.sh "$O/package/"
cd "$B"
```

## Read back the publication

This path uses the saved observations. It regenerates the comparison from
Git and the archived reports, independently verifies the blocked capture
and repeats the negative tests with a freshly built verifier. The verifier
digest may vary by build path. Leave the original receipt bytes untouched.

```sh
python3.12 -B - "$PUB/evidence.tar.gz" "$O" <<'PY'
import sys, tarfile
with tarfile.open(sys.argv[1]) as a:
    assert len(a.getnames()) == len(set(a.getnames()))
    assert all(t.isdir() or t.isfile() for t in a)
    a.extractall(sys.argv[2], filter="data")
PY
cmp "$O/checks/before.history.log" "$O/checks/after.history.log"
cmp "$O/checks/audit.json" "$PUB/audit.json"
go run "$O/package/bindings.go" "$O/package/qualification.go"
for item in ancestry.tsv reconciliation.tsv bindings.json later-main.json prospective.json qualification.json review-controls.json; do
  cmp "$O/package/$item" "$PUB/$item"
done
gzip -dc "$PUB/membership.json.gz" | cmp "$O/package/membership.json" -
go -C tools/compilation-units build -mod=vendor -buildvcs=false -o "$O/bootstrap" .
rc=0
"$O/bootstrap" -root "$B" -verify "$O/capture" > "$O/validation.json" || rc=$?
test "$rc" = 2
jq -e '.status=="blocked" and .native_qualified==false' "$O/validation.json"
mkdir "$O/v4-source" "$O/v4" "$O/v5"
git archive afe5209af0896f266e1ddb78521cb753bddf045d tools/go.mod tools/compilation-units tools/internal/research "$DOC" | tar -xf - -C "$O/v4-source"
for gen in v4 v5; do
  case "$gen" in v4) ledger=retirement ;; v5) ledger=retirement-f1 ;; esac
  (cd "$DOC/$ledger" && shasum -a 256 -c SHA256SUMS)
  python3.12 -B - "$DOC/$ledger/evidence.tar.gz" "$O/$gen" <<'PY'
import sys, tarfile
with tarfile.open(sys.argv[1]) as a:
    assert len(a.getnames()) == len(set(a.getnames()))
    assert all(t.isdir() or t.isfile() for t in a)
    a.extractall(sys.argv[2], filter="data")
PY
done
sh "$O/package/audit.sh"
diff -I '"verifier"' "$PUB/audit.json" "$O/checks/audit.json"
```

The archive contains `capture/` with both snapshots, command streams,
producer, manifests and receipts, `checks/` with test logs, validator reports,
closure lists and public sealed receipt fields, and selected `tool/` outputs.
The combined runner is evidence for metadata inspection only. No live owner
capabilities, managed builds, compiler caches or job directories are required.
The separate [checksum manifest](SHA256SUMS) covers the published files
except itself.

## Repeat the local checks

Use common setup again. The following are the local command sequences,
grouped by prerequisite. The main and candidate regressions, baseline
historical checks and candidate identities were taken **before** the merge.
The source comparison can be repeated on the now-frozen objects. No branch
needs to move.

Use the [R6 role and input instructions](../../tooling-architecture/tool-r6/validation.md#reproduction)
and [R7 fixture instructions](../../tooling-architecture/tool-r7/validation.md#reproduction)
with the overrides below. Reuse the authenticated Darwin ARM64 archive
`91a44a2b8a716600ad94a4f143e156116620db8828086a6e3602291be9bd0bb4`
and existing caches. Export `GO_ARCHIVE`, `FORGE_CTEST_JUNIT_GO`, `MODULE_CACHE`,
`R1_CACHE`, `FIXTURES`, `CONAN_HOME`, `LLVM_CONFIG`, `LLVM_DIR`, `DIRECT`
and `VIRTUAL_ENV` as in those instructions. Use CMake/CTest 4.5.1, LLVM
23.1.5, the provisioned build environment, system Python for the libproc
cross-check, actionlint, ShellCheck and the already local Linux ARM64 image
pinned in [controls.sh](controls.sh). No image pull or external dependency
resolution is needed. Use the existing historical comparator installations
in `H` and `C` only for their original roles.

| Exported checkout paths | Pinned Git objects |
| --- | --- |
| `MAIN`, `BASE`, `OLD` | `d162439b4e30b2feffe8c388c75e24e6527afcff`, `555ef3de9486b372d7be9d2ac2e87e8d45042a28`, `18756d4e9f2d261aeaa7f3592bcf92881977cc7e` |
| `W`, `DISPOSABLE` | Two additional detached checkouts at `935fdc641b03f3afeccabfa1ceb7d7275a1bf589` |
| `V3ROOT`, `V4ROOT` | `afe666e06457added4eb79a376232891ffb9f9ee`, `afe5209af0896f266e1ddb78521cb753bddf045d` |
| `LATER` | `827e96d753a96bbbc25a75735c802431c7b38947`, the separate pre-publication comparison |
| `CURRENT` | `c2d0bf92e0e98f3f2ac95ba9e53e7fa93e548fc6`, the original miniature fixture pin |
| `R2`, `I`, `M` | `d9d34680da8c74ba06130c940926340472c2a4ad`, `137e807786a8c94cd017415fd80c4fbf3cadbdb3`, `8ad875fa00ec1c9030191f0a828325993e09a683` |
| `H`, `C`, `R5` | `00e7906d8ec7bc1a27661a16a4cc4ddbbdb7e6ec`, `3e7fca9a113c5dadccb4b7405dcc48244a5f7440`, `016ab9f7830195a8ef5ed9c9ee91b33e6c5a6ce9` |
| `ACCEPTED`, `SEALED` | `7c2784cf4134dda74d4d77e6b2f40eb7b1051729`, `8fccb4cb73252787a8698d6e520b68be67319c00` |

Use separate clean, detached linked checkouts for `BASE`, `W` and
`DISPOSABLE` with no ignored contents. Only `DISPOSABLE` may be mutated
by lifecycle tests. It needs a space in its path. Keep all temporary roots
outside the checkouts. Sealed jobs own their locks. On interruption follow
the existing [session procedures](../../tooling-architecture/tool-r3/README.md)
and retain unresolved state for inspection.

Export `F1_RAW` for the original nine local [F1 observations](../../tooling-architecture/tool-r7/f1.md#local-evidence-identities)
when available. It was set for both recorded checks. Without it, both commands
verify the 60 repository entries only. The two archived logs preserve the
original 69-entry check. The historical input used here matched the retained
`historical.json` byte for byte.

```sh
export PIN=d162439b4e30b2feffe8c388c75e24e6527afcff
export D="$B/docs/research/tooling-architecture"
export R="$D/tool-r4" S="$D/tool-r5" L="$D/tool-r6" U="$D/tool-r6-1" P="$D/tool-r7"
export HISTORY="$P/evidence/history/historical.json" A="$GO_ARCHIVE"
export R5_STAGE=1 R4_TEST_ROSETTA=1 CMAKE_BUILD_PARALLEL_LEVEL=2 FORGE_LINT_JOBS=2 CTEST_PARALLEL_LEVEL=1
mkdir "$O/checks" "$OUT"
cd "$O"
sh package/regression.sh main candidate > baseline.log
sh package/history.sh "$BASE" "$OLD" > checks/before.history.log
WORKER_REV=555ef3de9486b372d7be9d2ac2e87e8d45042a28 python3.12 -B "$R/offline.py" > checks/candidate.offline.json 2> candidate.offline.log
sh package/sealed.sh "$BASE" candidate

sh package/regression.sh integrated > integrated.log
sh package/regression.sh later > checks/later.log
sh package/prepare.sh > checks/preparation.log
sh package/sealed.sh "$W" integrated
sh package/sealed.sh "$DISPOSABLE" extra guard > checks/substitution.log
sh -x package/controls.sh > checks/controls.log 2>&1
sh package/replay.sh > checks/history.log
sh package/linux-history.sh
sh package/audit.sh > checks/receipt.log
sh package/tooling.sh > checks/tooling.log 2>&1
sh package/extra.sh > checks/extra.log 2>&1
sh -x package/cross-check.sh > checks/cross-check.log 2>&1
sh -x package/quality.sh > checks/quality.log 2>&1
shellcheck -s sh package/*.sh
cd "$B"
for suite in test_workspace test_workspace_reference; do
  python3.12 -B "tests/differential/$suite.py" -v > "$O/checks/$suite.log" 2>&1
done
python3.12 -B -c 'import runpy,unittest,sys
sys.argv=sys.argv[1:]
suite=runpy.run_path(sys.argv[0])["BuildConfig"]
result=unittest.TextTestRunner(verbosity=2).run(suite("test_native_gate_worker_validation"))
sys.exit(not result.wasSuccessful())' tests/integration/test_build.py build "$PWD" "$(command -v cmake)" "$LLVM_DIR" "$(dirname "$LLVM_CONFIG")" "$TMPDIR" ON "" Debug "Unix Makefiles" OFF "" 2 > "$O/checks/worker-selection.log" 2>&1
go vet "$O/audit/review.go" "$O/audit/receipt_test.go"
go vet "$O/package/bindings.go" "$O/package/qualification.go"
go run "$O/package/bindings.go" "$O/package/qualification.go"
```

The regression wrapper records the actual suite exits. Its checks for
expected exits and the pre-mutation disposable-tree checks in `sealed.sh`
were made explicit during packaging. The test overlays are stored as
`.go.txt` and copied to scratch with Go filenames. The wrappers preserve
the original producer commands. No LLVM tool flags are supplied to capture.
The following creates a **new local** archive. Fresh PIDs, paths, timings,
tool metadata and receipt hashes can differ. Compare source maps, embedded
identities, assertions and dispositions before interpreting any difference.

```sh
cd "$O"
cp baseline.log integrated.log candidate.offline.log checks/
cp checks/audit.json package/
gzip -n -c package/membership.json > package/membership.json.gz
COPYFILE_DISABLE=1 tar -czf package/evidence.tar.gz --exclude='*.entry' capture checks tool/bare.json tool/stages.json tool/reuse.json tool/live.json tool/live-guard.json tool/protected.json tool/lifecycle.json
cp "$PUB/README.md" "$PUB/reproduction.md" package/
(cd package; for name in *; do case "$name" in SHA256SUMS|membership.json) continue ;; esac; shasum -a 256 "$name"; done > SHA256SUMS)
```

Initial driver attempts used a Git export where a trusted checkout was
required, omitted the positional style-test arguments and omitted the image
in one Docker invocation. The first two diagnostics are retained in
`checks/initial-*.log`. Docker rejected the last invocation before starting
a container. Only the corrected checks contribute to the results.
