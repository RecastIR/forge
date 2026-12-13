#!/bin/sh
# Clean detached implementation, local offline tools and snapshots only.
set -eu
test "$(uname -sm)" = "Darwin arm64"
test "$(git -C "$W" rev-parse HEAD)" = "$WORKER_REV"
test "$WORKER_REV" = 0014d157241911dc6d6cdfbc2c086740317f889f
test "$(git -C "$DISPOSABLE" rev-parse HEAD)" = "$WORKER_REV"
test "$(command -v go)" = "$FORGE_CTEST_JUNIT_GO"
test -z "$(git -C "$W" status --porcelain --ignored)"
test "$W" != "$DISPOSABLE"
cd "$W"
case "$1" in
go)
    cd tools
    go build -trimpath -mod=vendor -buildvcs=false -o "$OUT/worker" ./ctest-junit
    go test -count=1 -mod=vendor -buildvcs=false ./... >"$OUT/go-all.log"
    go vet -mod=vendor -buildvcs=false ./...
    test -z "$(gofmt -l ctest-junit internal)"
    CGO_ENABLED=1 go test -count=1 -race -mod=vendor -buildvcs=false ./... >"$OUT/race.log"
    for target in ScanReport Mandatory Lift ConfiguredInventory Admission Receipt Completion Live; do
        case "$target" in
            ScanReport|Mandatory) pkg=./ctest-junit ;;
            Lift|ConfiguredInventory) pkg=./internal/ctestadmission ;;
            Admission) pkg=./internal/ctestreport ;;
            Receipt) pkg=./internal/ctestsession ;;
            Completion|Live) pkg=./internal/cteststage ;;
        esac
        go test -mod=vendor -buildvcs=false -run '^$' -fuzz "^Fuzz${target}$" -fuzztime 15s \
            -parallel 2 "$pkg" >"$OUT/fuzz-$target.log"
    done ;;
offline)
    make -C "$C" tools-ctest-junit
    python3.12 -B "$R/offline.py" >"$OUT/offline.json"
    python3.12 -B "$D/junit-policy/selection_checks.py" --binary "$OUT/worker" ;;
admission)
    python3.12 -B "$R/corpus.py" "$OUT/bare.json" "$OUT/worker"
    python3.12 -B "$R/omissions.py" "$OUT/omissions.json" ;;
resource)
    python3.12 -B "$R/resources.py" >"$OUT/resources.json"
    python3.12 -B "$R/resource_omissions.py" >"$OUT/resource-omissions.json" ;;
lifecycle)
    test -z "$(git -C "$DISPOSABLE" status --porcelain --ignored)"
    ! git -C "$DISPOSABLE" symbolic-ref -q HEAD || exit 1
    python3.12 -B "$R/lifecycle.py" "$GO_ARCHIVE" "$DISPOSABLE" "$FIXTURES" >"$OUT/lifecycle.json" ;;
stage)
    "$DIRECT" -B "$S/preflight.py" >"$OUT/preflight.json"
    python3.12 -B "$S/stages.py" "$OUT/stages-bare.json" "$OUT/worker"
    python3.12 -B "$S/omit.py" >"$OUT/stage-omissions.json" ;;
session) python3.12 -B "$S/session.py" ;;
regression)
    for suite in test_coverage test_qualification_evidence; do
        code=0
        python3.12 -B "tests/differential/$suite.py" -v >"$OUT/r7.$suite.log" 2>&1 || code=$?
        echo "r7 $suite $code"
        test "$code" = 1
    done
    base=$(git -C "$CURRENT" rev-parse HEAD)
    python3.12 -B tests/differential/qualification.py --base-ref "$base" --structural-only --format json >"$OUT/structural.json"
    python3.12 -B tests/differential/qualification.py --base-ref "$base" --format json >"$OUT/historical.json" ;;
interpreter)
    "$VIRTUAL_ENV/bin/python" -B "$P/interpreter.py" >"$OUT/interpreter.json"
    for interpreter in "$VIRTUAL_ENV/bin/python" "$DIRECT" /opt/homebrew/opt/python@3.15/bin/python3.15; do
        "$interpreter" -B tests/integration/test_process_inventory.py -v
    done ;;
focused)
    python3.12 -B tests/differential/test_coverage.py StageOrchestrationTests -v
    for file in integration/test_build_guard integration/test_qualify_native_ctest differential/test_workspace differential/test_workspace_reference; do
        python3.12 -B "tests/$file.py" -v
    done
    python3.12 -B -c 'import runpy,unittest,sys
sys.argv=sys.argv[1:]
suite=runpy.run_path(sys.argv[0])["BuildConfig"]
result=unittest.TextTestRunner(verbosity=2).run(suite("test_native_gate_worker_validation"))
sys.exit(not result.wasSuccessful())' tests/integration/test_build.py build "$PWD" "$(command -v cmake)" "$LLVM_DIR" "$(dirname "$LLVM_CONFIG")" "$TMPDIR" ON "" Debug "Unix Makefiles" OFF "" 2
    actionlint
    git diff --check 34dcad2e1b13c1280f8babc14783b9f22aa2cb8a ;;
live|boundaries|controls|measure) "$VIRTUAL_ENV/bin/python" -B "$P/replay.py" "$1" ;;
omissions|reuse) "$VIRTUAL_ENV/bin/python" -B "$P/$1.py" ;;
captures)
    export GRAPH_ROOT="$(head -n 1 "$OUT/graph.log")"
    cd tools
    printf '{"Replace":{"%s/internal/ctestadmission/production_test.go":"%s/graph_test.go"}}' "$PWD" "$P" >"$OUT/production.json"
    go test -mod=vendor -buildvcs=false -count=1 -overlay="$OUT/production.json" -v -run '^TestApplicationCaptures$' ./internal/ctestadmission ;;
*) exit 2 ;;
esac
