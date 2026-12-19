#!/bin/bash
set -euo pipefail
umask 077
ulimit -c 0
cd "$R"
for mode in "$@"; do (
    D="$T/$mode"
    export TMPDIR="$D/tmp"
    F=$(mktemp -d "$T/scalar-XXXXXXXX")
    sed -n '/^core=(/,/^objs=()/p' "$T/focus.bash" > "$F/flags.bash"
    source "$F/flags.bash"
    for input in runtime/src/core/{runtime,process,registration,address_space,guest_memory,page_protection,realization_replay}.cpp \
        runtime/src/platform/darwin/host_memory.cpp "$X/scalar.cpp"; do
        target="$F/$(basename "$input" .cpp).o"
        "$CXX" "${flags[@]}" "${san[@]}" -c "$input" -o "$target"
        objs+=("$target")
    done
    "$CXX" -arch arm64 "${san[@]}" -Wl,-dead_strip "${objs[@]}" -o "$F/probe"
    python3.12 -B -Werror - "$F/probe" <<'PY'
import subprocess
import sys

subprocess.run(sys.argv[1:], stdin=subprocess.DEVNULL, timeout=30, check=True)
PY
); done
