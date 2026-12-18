#!/bin/bash
# Build only the inputs and host probes used by the two existing contracts.
set -euo pipefail
umask 077
ulimit -c 0
cd "$R"
F=$(mktemp -d "$T/contracts-XXXXXXXX")
export F
echo "$F"
python3.12 -B -Werror - <<'PY'
from hashlib import sha256
import os
from pathlib import Path
import sys

source = Path("tests/fixtures/generate.py").resolve()
data = source.read_bytes()
if sha256(data).hexdigest() != "4c505e7c3356ebaf6a2cf2b7c198131b6d93c74912a75ab2bb35416b032b9a82":
    raise ValueError("fixture source drift")
sys.path.insert(0, str(source.parent))

# The pinned generator has one entry point for the entire fixture build.
# Keep its setup and only the exact statements needed by these probes.
lines = data.decode().splitlines(keepends=True)
spans = [(1, 184), (363, 379), (383, 383), (387, 392), (410, 422), (482, 482), (520, 520),
         (565, 569), (581, 595), (597, 599), (605, 616)]
ns = dict(__file__=str(source), __name__="focused")
code = "".join("".join(lines[i-1:j]) for i, j in spans)
exec(compile(code, str(source), "exec"), ns)
tools = ("llvm-mc", "lld-link", "llvm-dlltool", "clang", "llvm-readobj")
ns["generate"](Path(os.environ["F"]), *(Path(os.environ["L"]) / tool for tool in tools))
PY
check_contract() {
    python3.12 -B -Werror - "$@" <<'PY'
import subprocess
import sys
from pathlib import Path

subprocess.run(sys.argv[1:], stdin=subprocess.DEVNULL, check=True, timeout=30)
print(Path(sys.argv[1]).name, "passed")
PY
}
for mode in "$@"; do (
    D="$T/$mode"
    export TMPDIR="$D/tmp"
    sed -n '/^core=(/,/^objs=()/p; /^libs=(/,+1p' "$T/focus.bash" > "$F/flags.bash"
    source "$F/flags.bash"
    for unit in "${core[@]}" "${ir[@]}"; do objs+=("$D/obj/${unit##*/}.o"); done
    "$CXX" "${flags[@]}" "${san[@]}" -c compiler/src/output/publication.cpp -o "$F/publication.o"
    for name in recovery lift; do
        "$CXX" "${flags[@]}" "${san[@]}" -c "tests/unit/$name.cpp" -o "$F/test-$name.o"
        "$CXX" -arch arm64 "${san[@]}" --ld-path="$L/ld64.lld" \
          -Wl,--threads=1,--thinlto-jobs=1,--lto-O0,--lto-CGO0,-dead_strip,-cache_path_lto,"$D/tmp/lto" \
          "$F/test-$name.o" "$F/publication.o" "${objs[@]}" -L"$SDKROOT/usr/lib" -lc++ -lc++abi \
          $("$LLVM_CONFIG" --link-static --ldflags --libs "${libs[@]}" --system-libs) -o "$F/$mode-$name"
    done
    cd "$F"
    check_contract "$F/$mode-recovery" {stack,leaves,jump,indirect,last-error,executable-noreturn,crt-initterm}.exe \
        executable-{bounded-call,forward-call,call-input-limits,cursor-call}.exe
    check_contract "$F/$mode-lift" {add,cfg,image,stack}.exe
); done
