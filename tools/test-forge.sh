#!/bin/sh
# Run the same mandatory stages locally and in Forge CI.
set -eu
repo=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
cd "$repo"
usage() {
    echo "usage: $0 --all | --native | --native-dev | --native-sanitize | --native-presets | --references | --executable-reference | --differential | --differential-debug | --differential-release | --differential-negative" >&2
    exit 2
}
test "$#" = 1 || usage
valid_ctest_workers() {
    case "$1" in
        ''|0*|*[!0123456789]*) return 1 ;;
    esac
    test "${#1}" -le 10 && test "$1" -le 2147483647
}
case "$1" in
--all | --native | --native-dev | --native-sanitize | --native-presets)
    CTEST_PARALLEL_LEVEL=${CTEST_PARALLEL_LEVEL:-1}
    if ! valid_ctest_workers "$CTEST_PARALLEL_LEVEL"; then
        echo 'CTEST_PARALLEL_LEVEL must be a decimal integer from 1 to 2147483647 without leading zeros.' >&2
        exit 2
    fi
    export CTEST_PARALLEL_LEVEL ;;
esac
suite=tests/differential
case ${BUILD_ROOT:-build} in
    /*) ;;
    *) BUILD_ROOT="$repo/${BUILD_ROOT:-build}" ;;
esac
export BUILD_ROOT
# The incumbent shell can write before Make. Reject private roots and borrowed
# outputs here too, including an exact BUILD_DIR passed through the environment.
ordinary_build() {
    python3 -B cmake/build_guard.py --publication "$BUILD_ROOT" "${BUILD_DIR:-}" "$@"
}
ordinary_build "${GITHUB_OUTPUT:-}" "${GITHUB_STEP_SUMMARY:-}" "${FORGE_CI_TIMING_FILE:-}"
export FORGE_TEST_RUN_ID="${FORGE_TEST_RUN_ID:-$(python3 -c 'import uuid; print(uuid.uuid4())')}"
stage() (
    name=$1
    shift
    start=$(date +%s)
    rc=0
    FORGE_CI_TIMING_SUMMARY="${GITHUB_STEP_SUMMARY:-}" "$@" || rc=$?
    ordinary_build "${GITHUB_OUTPUT:-}" "${GITHUB_STEP_SUMMARY:-}" "${FORGE_CI_TIMING_FILE:-}" || exit 1
    if test -n "${GITHUB_OUTPUT:-}"; then
        outcome=success
        if test "$rc" != 0; then outcome=failure; fi
        echo "$name=$outcome" >> "$GITHUB_OUTPUT"
    fi
    if test -n "${GITHUB_STEP_SUMMARY:-}"; then
        elapsed=$(( $(date +%s) - start ))
        printf -- '- %s took %ss (exit %s)\n' "$name" "$elapsed" "$rc" >> "$GITHUB_STEP_SUMMARY"
    fi
    if test -n "${FORGE_CI_TIMING_FILE:-}"; then
        elapsed=$(( $(date +%s) - start ))
        printf '%s\t%s\t%s\n' "$name" "$elapsed" "$rc" >> "$FORGE_CI_TIMING_FILE"
    fi
    return "$rc"
)

run_differential_stage() {
    ordinary_build "$BUILD_ROOT/differential" || return 1
    case "$1" in
        debug)
            generator=${FORGE_DIFF_DEBUG_GENERATOR:-Xcode}
            case "$generator" in
                Xcode | Ninja) ;;
                *) echo "Debug differential generator must be Xcode or Ninja." >&2; return 2 ;;
            esac
            CMAKE_GENERATOR="$generator" stage debug ./tools/run-differential.sh --all --record-tools \
                --jobs "${FORGE_DIFF_JOBS:-1}" --config debug --forge "$BUILD_ROOT/sanitize/forge" ;;
        release)
            CMAKE_GENERATOR="${CMAKE_GENERATOR:-Unix Makefiles}" stage release ./tools/run-differential.sh --all --record-tools \
                --jobs "${FORGE_DIFF_JOBS:-1}" --config release --forge "$BUILD_ROOT/dev/forge" ;;
        negative)
            CMAKE_GENERATOR="${CMAKE_GENERATOR:-Unix Makefiles}" stage negative_tests \
                python3 -B "$suite/test_native_differential.py" --forge "$BUILD_ROOT/dev/forge" --record-suite ;;
    esac
}

run_differential() (
    status=0
    for selection in debug release negative; do
        run_differential_stage "$selection" || status=1
    done
    exit "$status"
)
require_native() {
    test "$(uname -sm)" = 'Darwin arm64' || { echo "Full native tests require macOS arm64." >&2; exit 1; }
}

native_tests() (
    preset=$1
    export FORGE_TEST_PROVISIONING=1
    result="$BUILD_ROOT/$preset/required-tests.xml"
    export FORGE_CI_TIMING_FILE="$BUILD_ROOT/$preset/stages.tsv"
    ordinary_build "$BUILD_ROOT/$preset" "$FORGE_CI_TIMING_FILE" "$result" "${FORGE_MEMORY_EVENT_EVIDENCE:-}" || exit "$?"
    mkdir -p "$BUILD_ROOT/$preset"
    printf 'stage\tseconds\texit_code\n' > "$FORGE_CI_TIMING_FILE"
    # A fresh result is necessary even when reusing a configured build tree.
    if test -f "$result"; then unlink "$result"; fi
    export FORGE_NATIVE_GATE="$preset"
    if test -z "${FORGE_MEMORY_EVENT_EVIDENCE:-}"; then
        capture=$(mktemp -d "$BUILD_ROOT/$preset/local-memory.XXXXXXXX")
        export FORGE_MEMORY_EVENT_EVIDENCE="$capture/memory-events.json"
        export FORGE_MEMORY_EVENT_CONFIGURATION="$preset"
    fi
    name=$preset
    if test "$name" = dev; then name=debug; fi
    ctest_args="--test-output-size-passed 1048576 --test-output-size-failed 1048576 --output-junit \"$result\""
    if test "${FORGE_MACOS_TOOLCHAIN:-}" = matched; then
        # Preserve JUnit and continue other cases if a qualification runtime stalls.
        ctest_args="$ctest_args --timeout 900"
    fi
    stage "$name" make test PRESET="$preset" BUILD_TESTING=ON CTEST_ARGS="$ctest_args" || {
        failed=$?
        python3 -B tools/native_oracles.py --preset "$preset" "$result" || :
        exit "$failed"
    }
    stage "${preset}_oracles" python3 -B tools/native_oracles.py --preset "$preset" "$result"
)

release_tests() (
    unset FORGE_MEMORY_EVENT_CONFIGURATION FORGE_MEMORY_EVENT_EVIDENCE
    export FORGE_NATIVE_GATE=release
    result="$BUILD_ROOT/release/required-tests.xml"
    ordinary_build "$BUILD_ROOT/release" "$result" || exit "$?"
    mkdir -p "$BUILD_ROOT/release" || exit "$?"
    if test -f "$result"; then unlink "$result" || exit "$?"; fi
    selection=$(python3 -B tools/native_oracles.py --suite release --ctest-regex) || exit "$?"
    # Make consumes one of the doubled terminal dollars in its exported variable.
    make test PRESET=release BUILD_TESTING=ON \
        CTEST_ARGS="--test-output-size-passed 1048576 --test-output-size-failed 1048576 --output-junit \"$result\" -R \"$selection\$\"" || exit "$?"
    python3 -B tools/native_oracles.py --suite release --preset release "$result"
)

check_layout() {
    test ! -f "$BUILD_ROOT/CMakeCache.txt" &&
        test -z "$(find . -maxdepth 1 -type d -name 'build-*' -print)" &&
        test -z "$(git status --porcelain --untracked-files=all)"
}

case "$1" in
--native)
    require_native
    stage formatting make format-check
    stage lint make lint
    native_tests dev
    native_tests sanitize ;;
--native-dev | --native-sanitize)
    require_native
    native_tests "${1#--native-}"
    check_layout ;;
--native-presets)
    require_native
    status=0
    release_args=${CMAKE_ARGS:-}
    xcode_args=$release_args
    if test -n "${FORGE_PRESET_CCACHE:-}"; then
        release_args="$release_args -DCMAKE_CXX_COMPILER_LAUNCHER=\"$FORGE_PRESET_CCACHE\""
        xcode_args="$xcode_args -DCMAKE_XCODE_ATTRIBUTE_C_COMPILER_LAUNCHER=\"$FORGE_PRESET_CCACHE\""
    fi
    if test "${FORGE_RELEASE_PROVISION:-success}" = success; then
        CMAKE_ARGS="$release_args" stage release release_tests || status=1
    else
        status=1
    fi
    if test "${FORGE_XCODE_PROVISION:-success}" = success && ordinary_build "$BUILD_ROOT/xcode"; then
        CMAKE_ARGS="$xcode_args" stage xcode_debug make test PRESET=xcode CONFIG=Debug CTEST_ARGS='-R ^cli$$' || status=1
        test -x "$BUILD_ROOT/xcode/Debug/forge" || status=1
        if ordinary_build "$BUILD_ROOT/xcode" && stage xcode_release_build cmake --build "$BUILD_ROOT/xcode" --config Release; then
            ordinary_build "$BUILD_ROOT/xcode" && stage xcode_release_ctest ctest --test-dir "$BUILD_ROOT/xcode" --output-on-failure --no-tests=error -C Release -R '^cli$' || status=1
            test -x "$BUILD_ROOT/xcode/Release/forge" || status=1
        else
            status=1
        fi
    else
        status=1
    fi
    stage layout check_layout || status=1
    exit "$status" ;;
--references)
    docker info >/dev/null || { echo "Start a Docker engine with Linux amd64 support for the pinned MinGW and Wine images." >&2; exit 1; }
    python3 -B "$suite/manifests.py"
    python3 -B "$suite/test_fixture_shape.py"
    stage build ./tools/build-windows-fixtures.sh --all
    stage capture ./tools/run-windows-references.sh --all
    stage wine_tests python3 -B "$suite/reference/test_wine.py" ;;
--executable-reference)
    ordinary_build "$BUILD_ROOT/dev/fixtures/Debug"
    stage executable_reference python3 -B "$repo/tests/integration/test_executable.py" reference \
        "$BUILD_ROOT/dev/fixtures/Debug" ;;
--differential-debug | --differential-release | --differential-negative)
    run_differential_stage "${1#--differential-}" ;;
--differential)
    status=0
    run_differential || status=1
    # The hosted regression-gate independently verifies the downloaded evidence.
    if test "${GITHUB_ACTIONS:-}" != true; then
        outcome=success
        if test "$status" != 0; then outcome=failure; fi
        python3 -B "$suite/coverage_report.py" --comparison "$outcome" || status=1
    fi
    exit "$status" ;;
--all)
    native=success
    references=success
    compare=skipped
    "$repo/tools/test-forge.sh" --native || native=failure
    "$repo/tools/test-forge.sh" --references || references=failure
    if test "$native/$references" = success/success; then
        "$repo/tools/test-forge.sh" --executable-reference || references=failure
    fi
    if test "$native/$references" = success/success; then
        compare=success
        run_differential || compare=failure
    fi
    exec python3 -B "$suite/coverage_report.py" --local-jobs "$native" "$references" "$compare" ;;
*) usage ;;
esac
