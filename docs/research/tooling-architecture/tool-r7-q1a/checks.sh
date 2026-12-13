#!/bin/sh
set -eu
cd "$B"
test "$(git rev-parse HEAD)" = "$WORKER_REV"
export GOMAXPROCS=1
# Q1's unchanged checks include its ten omission controls.
Q="$Q1" sh -x "$Q1/checks.sh"
python3.12 -B "$Q/omissions.py" > "$O/checks/f1-omissions.json"
python3.12 -B -c 'import runpy,unittest,sys
sys.argv=sys.argv[1:]
suite=runpy.run_path(sys.argv[0])["BuildConfig"]
result=unittest.TextTestRunner(verbosity=2).run(suite("test_native_qualification_evidence"))
sys.exit(not result.wasSuccessful())' tests/integration/test_build.py build "$PWD" "$(command -v cmake)" "$LLVM_DIR" "$(dirname "$LLVM_CONFIG")" "$TMPDIR" ON "" Debug "Unix Makefiles" OFF "" 2 > "$O/checks/native-qualification-evidence.log" 2>&1
export BUILD_ROOT="$O/quality" GOFLAGS=-p=2
(
 make format-check
 CACHE_ONLY=1 make provision PRESET=lint
 make lint
) > "$O/checks/quality.log" 2>&1
echo 'Q1a checks complete'
