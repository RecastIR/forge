# A2.REC.8 focused probe build. The unit list and flags follow the committed recipe in
# ../a2-rec3/replay.md as amended by A2.REC.5-Release (frame_store, --ld-path). It links
# the compiler subset with probe.cpp. No CLI, runtime, output pipeline or full build.
# Requires R (repository), T (scratch), L (LLVM bin), LLVM_CONFIG, CXX and SDKROOT.
set -euo pipefail
cd "$R"
D="$T/probe"
mkdir -p "$D"/{obj,tmp/lto,out}
export TMPDIR="$D/tmp"
cat > "$D/profile.cmake" <<'CMAKE'
set(PROJECT_SOURCE_DIR "$ENV{R}")
set(PROJECT_BINARY_DIR "${CMAKE_CURRENT_LIST_DIR}")
include("${PROJECT_SOURCE_DIR}/cmake/native_target.cmake")
execute_process(COMMAND "$ENV{L}/clang" "--target=${FORGE_NATIVE_TARGET_TRIPLE}"
  "-mcpu=${FORGE_NATIVE_TARGET_CPU}" -std=c11 -ffreestanding -fno-lto -S -emit-llvm -O0
  -Wall -Wextra -Wpedantic -Wconversion -Wshadow -I runtime/include -I runtime/src
  -I "${FORGE_NATIVE_GENERATED_INCLUDE}" compiler/probes/native_abi.c
  -o "${PROJECT_BINARY_DIR}/native-abi.ll"
  COMMAND_ERROR_IS_FATAL ANY)
file(READ "${PROJECT_BINARY_DIR}/native-abi.ll" FORGE_NATIVE_ABI_IR)
configure_file(compiler/probes/native_abi_ir.h.in
  "${FORGE_NATIVE_GENERATED_INCLUDE}/forge/native_abi_ir.h" @ONLY)
CMAKE
cmake -P "$D/profile.cmake"
core=(diagnostic pe/input pe/pe analysis/analysis
      lift/{branch_proof,call_inputs,cfg,jump_table,guarded_call,initializer_table}
      lift/{bounded_table,recovery,leaf_recovery,operands,integer,local_call,frame_store})
ir=(compilation_profile analysis/exception_scope target/{configuration,native_abi}
    lift/{address_fact,call_flow,group_analysis,memory,image_memory,execution_context,execution_checks,executable,lift})
flags=(-std=c++20 -O0 -arch arm64 -fno-rtti -fexceptions -Wall -Wextra -Wpedantic -Wconversion -Wshadow
       -Icompiler/src -Iruntime/include -Iruntime/src -I"$D/generated" -isystem "$("$LLVM_CONFIG" --includedir)")
objs=()
step() {
    local began=$SECONDS
    "$@"
    printf '%3ds %s\n' "$((SECONDS - began))" "${*: -1}"
}
for unit in "${core[@]}" "${ir[@]}"; do
    name=${unit##*/}
    step "$CXX" "${flags[@]}" -fno-omit-frame-pointer -MMD -MF "$D/obj/$name.d" \
      -c "compiler/src/$unit.cpp" -o "$D/obj/$name.o"
    objs+=("$D/obj/$name.o")
done
step "$CXX" "${flags[@]}" -fno-omit-frame-pointer -MMD -MF "$D/obj/probe.d" \
  -c "$A/a2-rec8/probe.cpp" -o "$D/obj/probe.o"
libs=(debuginfodwarf object x86disassembler x86desc x86info
      core transformutils analysis irreader asmparser aarch64codegen aarch64desc aarch64info)
step "$CXX" -arch arm64 -fno-omit-frame-pointer --ld-path="$L/ld64.lld" \
  -Wl,--threads=1,--thinlto-jobs=1,--lto-O0,--lto-CGO0,-dead_strip,-cache_path_lto,"$D/tmp/lto" \
  "$D/obj/probe.o" "${objs[@]}" -L"$SDKROOT/usr/lib" -lc++ -lc++abi \
  $("$LLVM_CONFIG" --link-static --ldflags --libs "${libs[@]}" --system-libs) -o "$D/out/probe"
