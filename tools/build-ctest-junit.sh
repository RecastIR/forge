#!/bin/sh
set -eu
repo=$(CDPATH= cd -P -- "$(dirname -- "$0")/.." && pwd -P)
exec python3 -I -B "$repo/tools/provision_ctest_junit.py" "$@"
