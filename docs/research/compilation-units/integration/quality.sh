set -eu
cd "$B"
for file in integration/test_build_guard integration/test_qualify_native_ctest differential/test_differential; do
 python3.12 -B "tests/$file.py" -v > "$O/checks/${file#*/}.log" 2>&1
done
python3.12 -B tests/integration/test_style.py "$B" "$(dirname "$LLVM_CONFIG")" "$TMPDIR" > "$O/checks/test_style.log" 2>&1
actionlint
for name in $(git ls-files '*.sh' | grep -E '^(tools/|\.github/actions/)'); do
 case $(head -1 "$name") in
 *bash*) bash -n "$name" ;;
 *) sh -n "$name" ;;
 esac
done
git diff --check 555ef3de9486b372d7be9d2ac2e87e8d45042a28 HEAD
make format-check
export BUILD_ROOT="$O/quality"
CACHE_ONLY=1 make provision PRESET=lint
make lint
