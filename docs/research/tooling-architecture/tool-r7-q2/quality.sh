#!/bin/sh
set -eu
cd "$B"
export GOFLAGS='' GOMAXPROCS=1
go -C tools build -mod=vendor -buildvcs=false ./...
go -C tools vet -mod=vendor -buildvcs=false ./...
test -z "$(git ls-files 'tools/*.go' ':!tools/vendor/' | xargs gofmt -l)"
go -C tools test -mod=vendor -buildvcs=false -count=1 -v -p 1 ./... > "$O/checks/go.log" 2>&1
CGO_ENABLED=1 GORACE=atexit_sleep_ms=0 go -C tools test -race -mod=vendor -buildvcs=false -count=1 -v -p 1 ./... > "$O/checks/race.log" 2>&1
for name in $(git ls-files '*.sh' | grep -E '^(tools/|\.github/actions/)'); do
 case $(head -1 "$name") in
 *bash*) bash -n "$name" ;;
 *) sh -n "$name" ;;
 esac
done
python3.12 -B -c 'import runpy,unittest,sys
sys.argv=sys.argv[1:]
suite=runpy.run_path(sys.argv[0])["BuildConfig"]
tests=unittest.TestSuite(suite(name) for name in ("test_native_gate_worker_validation", "test_native_qualification_evidence"))
result=unittest.TextTestRunner(verbosity=2).run(tests)
sys.exit(not result.wasSuccessful())' tests/integration/test_build.py build "$PWD" "$(command -v cmake)" "$LLVM_DIR" "$(dirname "$LLVM_CONFIG")" "$TMPDIR" ON "" Debug "Unix Makefiles" OFF "" 2
