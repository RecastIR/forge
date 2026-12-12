#!/bin/sh
set -eu
case $0 in
    */*) directory=${0%/*} ;;
    *) directory=. ;;
esac
exec python3 -I -B -- "$directory/provision_ctest_junit.py" "$@"
