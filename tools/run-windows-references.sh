#!/bin/sh
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
root=${BUILD_ROOT:-build}
case "$root" in
    /*) ;;
    *) root="$repo/$root" ;;
esac
python3 -B "$repo/cmake/build_guard.py" "$root/differential/reference/windows-x64/wine"
exec python3 -B "$repo/tests/differential/reference/run.py" "$@"
