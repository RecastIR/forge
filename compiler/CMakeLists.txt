forge_llvm_tool(clang)
set(native_abi_probe "${CMAKE_CURRENT_SOURCE_DIR}/probes/native_abi.c")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
  "${native_abi_probe}" "${PROJECT_SOURCE_DIR}/runtime/src/native_contract.h"
  "${PROJECT_SOURCE_DIR}/runtime/src/native_contract_values.def"
  "${PROJECT_SOURCE_DIR}/runtime/src/native_target_observation.h")
execute_process(COMMAND "${clang}" "--target=${FORGE_NATIVE_TARGET_TRIPLE}"
  "-mcpu=${FORGE_NATIVE_TARGET_CPU}" -std=c11
  -ffreestanding -fno-lto -S -emit-llvm -O0
  -Wall -Wextra -Wpedantic -Wconversion -Wshadow
  -I "${PROJECT_SOURCE_DIR}/runtime/include" -I "${PROJECT_SOURCE_DIR}/runtime/src"
  -I "${FORGE_NATIVE_GENERATED_INCLUDE}" "${native_abi_probe}"
  -o "${CMAKE_CURRENT_BINARY_DIR}/native-abi.ll"
  RESULT_VARIABLE native_abi_status ERROR_VARIABLE native_abi_error)
if(NOT native_abi_status STREQUAL "0")
  message(FATAL_ERROR "Cannot independently observe the selected target's native ABI: ${native_abi_error}")
endif()
file(READ "${CMAKE_CURRENT_BINARY_DIR}/native-abi.ll" FORGE_NATIVE_ABI_IR)
configure_file(probes/native_abi_ir.h.in
  "${FORGE_NATIVE_GENERATED_INCLUDE}/forge/native_abi_ir.h" @ONLY)

add_library(forge_core STATIC
  src/diagnostic.cpp src/compilation_profile.cpp
  src/target/configuration.cpp src/target/native_abi.cpp
  src/pe/input.cpp src/pe/pe.cpp src/pe/dependencies.cpp
  src/analysis/analysis.cpp src/analysis/exception_scope.cpp
  src/lift/branch_proof.cpp src/lift/call_inputs.cpp src/lift/address_fact.cpp src/lift/cfg.cpp src/lift/jump_table.cpp src/lift/guarded_call.cpp src/lift/local_call.cpp src/lift/frame_store.cpp src/lift/initializer_table.cpp src/lift/bounded_table.cpp src/lift/recovery.cpp src/lift/leaf_recovery.cpp src/lift/call_flow.cpp
  src/lift/operands.cpp src/lift/group_analysis.cpp src/lift/execution_context.cpp src/lift/execution_checks.cpp
  src/lift/integer.cpp src/lift/memory.cpp src/lift/image_memory.cpp src/lift/lift.cpp src/lift/executable.cpp
  src/output/publication.cpp src/output/executable.cpp src/output/build_environment.cpp src/output/darwin.cpp)
configure_forge_output(forge_core ARCHIVE_OUTPUT_DIRECTORY LIBRARY_OUTPUT_PATH)
target_include_directories(forge_core PUBLIC src "${PROJECT_SOURCE_DIR}/runtime/include")
target_include_directories(forge_core PRIVATE "${FORGE_NATIVE_GENERATED_INCLUDE}" "${PROJECT_SOURCE_DIR}/runtime/src")
target_include_directories(forge_core SYSTEM PUBLIC ${LLVM_INCLUDE_DIRS})
target_link_libraries(forge_core PUBLIC LLVMDebugInfoDWARF LLVMObject LLVMTransformUtils LLVMCore
  LLVMIRReader LLVMAsmParser LLVMAArch64CodeGen LLVMAArch64Desc LLVMAArch64Info
  LLVMX86Disassembler LLVMX86Desc LLVMX86Info)
target_link_options(forge_core INTERFACE ${sanitizer_link_flags})
if(APPLE AND TARGET LTO)
  # The release archive contains ThinLTO objects. Use the matching LLVM bitcode reader.
  target_link_options(forge_core INTERFACE "LINKER:-lto_library,$<TARGET_FILE:LTO>")
endif()
configure_forge_cxx(forge_core)
