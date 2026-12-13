#!/bin/sh
set -eu
cd "$B"
test "$(git rev-parse HEAD)" = "$WORKER_REV"
export GOFLAGS='' GOMAXPROCS=1
f=$O/checks
sh "$Q/regression.sh" corrected
for file in integration/test_trial_owner integration/test_qualify_native_ctest integration/test_build_guard \
            integration/test_process_inventory differential/test_differential differential/test_workspace \
            differential/test_workspace_reference; do
  python3.12 -B "tests/$file.py" -v > "$f/$(basename "$file").log" 2>&1
done
python3.12 -B "$Q/omissions.py" > "$f/omissions.json"
go -C tools build -mod=vendor -buildvcs=false ./...
go -C tools test -mod=vendor -buildvcs=false -count=1 -v -p 1 ./... > "$f/go.log" 2>&1
go -C tools vet -mod=vendor -buildvcs=false ./...
test -z "$(git ls-files 'tools/*.go' ':!tools/vendor/' | xargs gofmt -l)"
CGO_ENABLED=1 GORACE=atexit_sleep_ms=0 go -C tools test -race -mod=vendor -buildvcs=false -count=1 -v -p 1 ./... > "$f/race.log" 2>&1
python3.12 -B tests/integration/test_style.py "$B" "$(dirname "$LLVM_CONFIG")" "$TMPDIR" > "$f/test_style.log" 2>&1
python3.12 -B -c 'import runpy,unittest,sys
sys.argv=sys.argv[1:]
suite=runpy.run_path(sys.argv[0])["BuildConfig"]
result=unittest.TextTestRunner(verbosity=2).run(suite("test_native_gate_worker_validation"))
sys.exit(not result.wasSuccessful())' tests/integration/test_build.py build "$PWD" "$(command -v cmake)" "$LLVM_DIR" "$(dirname "$LLVM_CONFIG")" "$TMPDIR" ON "" Debug "Unix Makefiles" OFF "" 2 > "$f/worker-selection.log" 2>&1
actionlint
for name in $(git ls-files '*.sh' | grep -E '^(tools/|\.github/actions/)'); do
  case $(head -1 "$name") in
    *bash*) bash -n "$name" ;;
    *) sh -n "$name" ;;
  esac
done
git diff --check "$CAND" HEAD
echo 'Regression sequence complete'
