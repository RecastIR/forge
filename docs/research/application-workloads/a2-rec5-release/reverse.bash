#!/bin/bash
# Synthetic control only. The private driver accepts no such executable.
set -euo pipefail
mode=$1
cd "$O/head-$mode"
export TMPDIR="$PWD/tmp"
shasum -a 256 -c SHA256SUMS
san=(-fno-omit-frame-pointer)
case "$mode" in
    ordinary) ;;
    instrumented) san+=(-fsanitize=address,undefined -fno-sanitize-recover=all) ;;
    *) exit 2 ;;
esac
python3.12 -B - <<'PY'
from pathlib import Path
old = "for (const auto &site : savedSites) {"
src = Path("recovery.cpp").read_text()
if src.count(old) != 1:
    raise ValueError("saved recheck changed")
Path("reverse.cpp").write_text('#include "llvm/ADT/STLExtras.h"\n' +
                               src.replace(old, "for (const auto &site : llvm::reverse(savedSites)) {"))
PY
"$CXX" -std=c++20 -O0 -arch arm64 -fno-rtti -fexceptions \
    -Wall -Wextra -Wpedantic -Wconversion -Wshadow "${san[@]}" \
    -Isrc/compiler/src -Isrc/runtime/include -isystem "$("$LLVM_CONFIG" --includedir)" \
    -c reverse.cpp -o obj/reverse.o
"$CXX" -arch arm64 "${san[@]}" --ld-path="$L/ld64.lld" \
    -Wl,--threads=1,--thinlto-jobs=1,--lto-O0,--lto-CGO0,-dead_strip,-cache_path_lto,"$PWD/tmp/lto" \
    obj/{report,diagnostic,input,pe,analysis,branch_proof,call_inputs,initializer_table}.o \
    obj/{bounded_table,leaf_recovery,operands,integer,local_call,jump_table,reverse}.o \
    obj/logged-{cfg,frame_store,guarded_call}.o -L"$SDKROOT/usr/lib" -lc++ -lc++abi \
    $("$LLVM_CONFIG" --link-static --ldflags --libs debuginfodwarf object \
      x86disassembler x86desc x86info --system-libs) -o out/reverse
