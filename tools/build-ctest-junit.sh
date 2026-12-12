#!/bin/sh
set -eu
case $0 in
    */*) directory=${0%/*} ;;
    *) directory=. ;;
esac
case ${1-} in
    archive-identity|check-go)
        exec python3 -I -B -- "$directory/provision_ctest_junit.py" "$@"
        ;;
esac
echo 'tools-ctest-junit [sealed_session_required]: The combined xmltext reader requires a sealed session. See docs/research/tooling-architecture/tool-r4/README.md. Replay mutable v2 in a separate checkout at 3e7fca9a113c5dadccb4b7405dcc48244a5f7440.' >&2
exit 1
