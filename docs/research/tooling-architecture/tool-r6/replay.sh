#!/bin/sh
# Run from the review checkout. See validation.md for the prepared inputs.
set -eu
test "$(uname -sm)" = "Darwin arm64"
: "${W:?}" "${CURRENT:?}" "${I:?}" "${R5:?}" "${DISPOSABLE:?}" "${OUT:?}" "${DIRECT:?}"
: "${R2:?}" "${H:?}" "${M:?}" "${C:?}" "${GO_ARCHIVE:?}" "${R1_CACHE:?}" "${MODULE_CACHE:?}"
: "${FIXTURES:?}" "${LLVM_CONFIG:?}" "${CONAN_HOME:?}" "${FORGE_CTEST_JUNIT_GO:?}" "${VIRTUAL_ENV:?}"
test "$W" != "$DISPOSABLE"
test "$(git -C "$DISPOSABLE" rev-parse HEAD)" = "$(git -C "$W" rev-parse HEAD)"
test "$(git -C "$CURRENT" rev-parse HEAD)" = 02fd39b6a05bc034179c6054aa9e26334de2f6ac
test "$(git -C "$W" rev-parse HEAD)" = 9e8739a30a2cf245ee425096a96d5f0528b45e73
test "$(command -v go)" = "$FORGE_CTEST_JUNIT_GO"
test -z "$(git -C "$DISPOSABLE" status --porcelain --ignored)"
test -z "$(git -C "$W" status --porcelain --ignored)"
test "$(git -C "$DISPOSABLE" rev-parse --absolute-git-dir)" != "$(git -C "$W" rev-parse --absolute-git-dir)"
! git -C "$DISPOSABLE" symbolic-ref -q HEAD || exit 1
export D="$PWD/docs/research/tooling-architecture" A="$GO_ARCHIVE"
export R="$D/tool-r4" S="$D/tool-r5" L="$D/tool-r6" HISTORY="$OUT/history/historical.json"
export GOTOOLCHAIN=local GOENV=off GOWORK=off GOFLAGS= GOEXPERIMENT= GOPROXY=off GOSUMDB=off
export CGO_ENABLED=0 GOMAXPROCS=2 PYTHONDONTWRITEBYTECODE=1 R5_STAGE=1 R4_TEST_ROSETTA=1
export WORKER_REV="$(git -C "$W" rev-parse HEAD)"
mkdir "$OUT/history"
(
    cd tools
    go test -count=1 -mod=vendor -buildvcs=false ./... >"$OUT/go-all.log"
    go vet -mod=vendor -buildvcs=false ./...
    CGO_ENABLED=1 go test -count=1 -race -mod=vendor -buildvcs=false ./... >"$OUT/race.log"
    test -z "$(gofmt -l ctest-junit internal)"
    go build -trimpath -mod=vendor -buildvcs=false -o "$OUT/worker" ./ctest-junit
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
    done
)
python3.12 -B "$R/history.py" reader "$OUT/history"
GOMODCACHE="$R1_CACHE" python3.12 -B "$R/history.py" prototype "$OUT/history"
make -C "$C" tools-ctest-junit
python3.12 -B "$R/offline.py" >"$OUT/offline.json"
python3.12 -B "$D/junit-policy/selection_checks.py" --binary "$OUT/worker"
python3.12 -B "$R/omissions.py" "$OUT/omissions.json"
python3.12 -B "$R/resources.py" >"$OUT/resources.json"
python3.12 -B "$R/resource_omissions.py" >"$OUT/resource-omissions.json"
python3.12 -B "$R/lifecycle.py" "$GO_ARCHIVE" "$DISPOSABLE" "$FIXTURES" >"$OUT/lifecycle.json"
python3.12 -B "$R/corpus.py" "$OUT/bare.json" "$OUT/worker"
"$DIRECT" -B "$S/preflight.py" >"$OUT/preflight.json"
python3.12 -B "$S/stages.py" "$OUT/stages-bare.json" "$OUT/worker"
python3.12 -B "$S/omit.py" >"$OUT/stage-omissions.json"
python3.12 -B "$S/session.py"
"$VIRTUAL_ENV/bin/python" -B "$L/interpreter.py" >"$OUT/interpreter.json"
python3.12 -B "$L/live_corpus.py"
python3.12 -B "$L/controls.py"
python3.12 -B "$L/boundaries.py"
python3.12 -B "$L/measure.py"

regression() {
    for suite in test_coverage test_qualification_evidence; do
        status=0
        (cd "$1" && python3.12 -B "tests/differential/$suite.py" -v) >"$OUT/$2.$suite.log" 2>&1 || status=$?
        test "$status" = "$3"
    done
}
regression "$I" i 0
regression "$CURRENT" current 0
regression "$R5" r5 1
regression "$W" r6 1
base=$(git -C "$CURRENT" rev-parse HEAD)
(cd "$W" && python3.12 -B tests/differential/qualification.py --base-ref "$base" --structural-only --format json) >"$OUT/r6.structural.json"
(cd "$W" && python3.12 -B tests/differential/qualification.py --base-ref "$base" --format json) >"$OUT/r6.historical.json"
python3.12 -B "$L/assessment.py" >"$OUT/qualification.json"
python3.12 -B tests/differential/test_coverage.py StageOrchestrationTests -v
python3.12 -B tests/differential/test_workspace.py -v
python3.12 -B tests/differential/test_workspace_reference.py -v
python3.12 -B -c 'import runpy,unittest,sys
sys.argv=sys.argv[1:]
suite=runpy.run_path(sys.argv[0])["BuildConfig"]
result=unittest.TextTestRunner(verbosity=2).run(suite("test_native_gate_worker_validation"))
sys.exit(not result.wasSuccessful())' tests/integration/test_build.py build "$PWD" "$(command -v cmake)" "$LLVM_DIR" "$(dirname "$LLVM_CONFIG")" "$TMPDIR" ON "" Debug "Unix Makefiles" OFF "" 2
make format-check
CACHE_ONLY=1 make provision PRESET=lint
make lint
actionlint
git diff --check 9c9271e5d6d26e79b993e2b3977f4cae4644ecea
