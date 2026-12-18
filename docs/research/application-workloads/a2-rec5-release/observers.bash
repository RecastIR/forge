#!/bin/bash
# One profile and one revision at a time. No workload is opened here.
set -euo pipefail
umask 077
ulimit -c 0
base=1269f9182dd6345993101a90b4e0402c195eb122
side=$1
mode=$2
case "$side" in
    base) rev=$base ;;
    head) rev=$(git rev-parse --verify "$H^{commit}"); git merge-base --is-ancestor "$base" "$rev" ;;
    *) exit 2 ;;
esac
flags=(-std=c++20 -O0 -arch arm64 -fno-rtti -fexceptions
       -Wall -Wextra -Wpedantic -Wconversion -Wshadow
       -Isrc/compiler/src -Isrc/runtime/include -isystem "$("$LLVM_CONFIG" --includedir)")
san=(-fno-omit-frame-pointer)
case "$mode" in
    ordinary) ;;
    instrumented) san+=(-fsanitize=address,undefined -fno-sanitize-recover=all) ;;
    *) exit 2 ;;
esac
test "$("$LLVM_CONFIG" --version)" = 23.1.5
test "$PWD" = "$R"
case "$O" in "$R"/build/tmp/*) ;; *) exit 2 ;; esac
job="$O/$side-$mode"
mkdir "$job"
mkdir -p "$job"/{src,obj,out,tmp/lto}
git show -s --format='%H %T' "$rev" | tee "$job/revision"
binding=docs/research/application-workloads/a2-crt1/binding.cpp
git archive "$rev" compiler/src runtime/include "$binding" | tar -xf - -C "$job/src"
git ls-tree -r "$rev" compiler/src runtime/include "$binding" >"$job/blobs"
cd "$job"
export TMPDIR="$PWD/tmp"
python3.12 -B -Werror - <<'PY'
from hashlib import sha1
from pathlib import Path
for row in Path("blobs").read_text().splitlines():
    mode, kind, oid, name = row.split(maxsplit=3)
    data = Path("src", name).read_bytes()
    if mode not in ("100644", "100755") or kind != "blob" or sha1(
            f"blob {len(data)}\0".encode() + data).hexdigest() != oid:
        raise ValueError(name)
PY
python3.12 -B -Werror "$D/prepare.py" "$side"
core=(diagnostic pe/input pe/pe analysis/analysis
      lift/{branch_proof,call_inputs,cfg,jump_table,guarded_call,initializer_table}
      lift/{bounded_table,recovery,leaf_recovery,operands,integer,local_call,frame_store})
compile_unit() {
    "$CXX" "${flags[@]}" "${san[@]}" -MMD -MF "obj/$2.d" -c "$1" -o "obj/$2.o"
}
link_observer() {
    local tool=$1
    shift
    "$CXX" -arch arm64 "${san[@]}" --ld-path="$L/ld64.lld" \
        -Wl,--threads=1,--thinlto-jobs=1,--lto-O0,--lto-CGO0,-dead_strip,-cache_path_lto,"$PWD/tmp/lto" \
        "$@" -L"$SDKROOT/usr/lib" -lc++ -lc++abi \
        $("$LLVM_CONFIG" --link-static --ldflags --libs debuginfodwarf object \
          x86disassembler x86desc x86info --system-libs) -o "out/$tool"
}
plain=()
logged=()
for unit in "${core[@]}"; do
    name=${unit##*/}
    compile_unit "src/compiler/src/$unit.cpp" "$name"
    plain+=("obj/$name.o")
    if test -f "$name.cpp"; then
        compile_unit "$name.cpp" "logged-$name"
        logged+=("obj/logged-$name.o")
    else
        logged+=("obj/$name.o")
    fi
done
compile_unit "src/$binding" binding
compile_unit report.cpp report
link_observer binding obj/binding.o "${plain[@]}"
link_observer report obj/report.o "${plain[@]}"
link_observer trace obj/report.o "${logged[@]}"
shasum -a 256 out/{binding,report,trace} *.cpp switch_guard.h >SHA256SUMS
