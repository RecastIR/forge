#!/bin/bash
# Run after both corrected #157 head builds, using independent scratch roots B and T.
set -euo pipefail
umask 077
ulimit -c 0
cd "$R"
test "$O" = "$T/checkpoint"
case "$O" in "$R"/build/tmp/*) ;; *) exit 2 ;; esac
case "$B" in "$R"/build/tmp/*) ;; *) exit 2 ;; esac
test "$B" != "$T"
test "$(git rev-parse "$H")" = "$H"
base=554f38bb9b7cf0e53107b781e3d4ddbbb1dfb761
git merge-base --is-ancestor "$base" "$H"
for mode in ordinary instrumented; do (
    for side in "$B" "$T"; do
        revision="$H"
        if [[ "$side" = "$B" ]]; then revision="$base"; fi
        job="$side/checkpoint/head-$mode"
        test "$(cat "$job/revision")" = "$(git show -s --format='%H %T' "$revision")"
        (cd "$job" && shasum -a 256 -c SHA256SUMS)
    done
    cd "$O/head-$mode"
    export TMPDIR="$PWD/tmp"
    python3.12 -B -Werror "$X/instrument.py"
    san=(-fno-omit-frame-pointer)
    if [[ "$mode" = instrumented ]]; then san+=(-fsanitize=address,undefined -fno-sanitize-recover=all); fi
    flags=(-std=c++20 -O0 -arch arm64 -fno-rtti -fexceptions
           -Wall -Wextra -Wpedantic -Wconversion -Wshadow
           -Isrc/compiler/src -Isrc/runtime/include -isystem "$("$LLVM_CONFIG" --includedir)")
    sed -n '/^compile_unit() {/,/^plain=()/p' "$D/observers.bash" > dispatch-link.bash
    source dispatch-link.bash
    for unit in on pair dispatch; do compile_unit "$unit.cpp" "$unit"; done
    common=(obj/{diagnostic,input,pe,analysis,branch_proof,call_inputs,initializer_table}.o
            obj/{bounded_table,leaf_recovery,operands,integer,local_call,jump_table}.o)
    link_observer on obj/on.o "${common[@]}" obj/{recovery,cfg,guarded_call,frame_store}.o
    for name in on pair; do
        link_observer "$name-trace" "obj/$name.o" "${common[@]}" obj/dispatch.o \
            obj/logged-{cfg,frame_store,guarded_call}.o
    done
    shasum -a 256 out/{on,on-trace,pair-trace} {on,pair,dispatch}.cpp > DISPATCH
); done
