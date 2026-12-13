if(BUILD_TESTING OR CMAKE_EXPORT_COMPILE_COMMANDS)
  find_package(Threads REQUIRED)
  # Build a second copy of the checked operation with a latch immediately before transfer.
  # The renamed symbols leave every ordinary contract test linked to the production archive.
  add_library(runtime_transfer_probe OBJECT EXCLUDE_FROM_ALL ../runtime/src/core/guest_memory.cpp)
  target_link_libraries(runtime_transfer_probe PRIVATE forge_runtime)
  target_compile_definitions(runtime_transfer_probe PRIVATE FORGE_RUNTIME_TEST_TRANSFER
    forge_rt_read_guest=forgeTestReadGuest forge_rt_write_guest=forgeTestWriteGuest
    forge_rt_validate_guest=forgeTestValidateGuest forge_rt_resolve_process_scalar=forgeTestResolveProcessScalar
    probeGuestWritePages=forgeTestProbeGuestWritePages checkGuestWrite=forgeTestCheckGuestWrite prepareGuestWrites=forgeTestPrepareGuestWrites
    checkGuestAccess=forgeTestCheckGuestAccess publishGuestWrite=forgeTestPublishGuestWrite
    forge_rt_report_scalar_boundary=forgeTestReportScalarBoundary)
  configure_forge_cxx(runtime_transfer_probe)
  # A second copy of the image query counts private-stretch steps, so the sparse-query test can
  # bound the work by realization records rather than by guest pages.
  add_library(runtime_query_probe OBJECT EXCLUDE_FROM_ALL ../runtime/src/core/image_query.cpp)
  target_link_libraries(runtime_query_probe PRIVATE forge_runtime)
  target_compile_definitions(runtime_query_probe PRIVATE FORGE_RUNTIME_TEST_QUERY
    isPrivatePage=forgeTestIsPrivatePage queryImageRegion=forgeTestQueryImageRegion
    probeOmittedImagePages=forgeTestProbeOmittedImagePages unavailableQueryOutput=forgeTestUnavailableQueryOutput
    queryImage=forgeTestQueryImage)
  configure_forge_cxx(runtime_query_probe)
  add_executable(runtime_contract unit/runtime.cpp unit/runtime_memory.cpp unit/runtime_process.cpp
    unit/runtime_console_process.cpp unit/runtime_write.cpp unit/runtime_startup_info.cpp unit/runtime_page_protection.cpp unit/runtime_memory_query.cpp
    unit/runtime_math_error.cpp unit/runtime_critical_section.cpp unit/runtime_dynamic_tls.cpp
    unit/runtime_address_space.cpp unit/runtime_commitment.cpp unit/runtime_page_state.cpp
    $<TARGET_OBJECTS:runtime_transfer_probe> $<TARGET_OBJECTS:runtime_query_probe>)
  target_link_libraries(runtime_contract PRIVATE forge_runtime Threads::Threads)
  # The runtime-only tests also consume the Forge expectations, without a Python or JSON library dependency.
  set(fatal_fixture "${CMAKE_CURRENT_SOURCE_DIR}/differential/fixtures/startup/amsg-exit/forge-stderr.json")
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${fatal_fixture}")
  file(READ "${fatal_fixture}" fatal_json)
  string(JSON fatal_count LENGTH "${fatal_json}")
  math(EXPR fatal_last "${fatal_count} - 1")
  set(fatal_cases "")
  foreach(index RANGE ${fatal_last})
    string(JSON key MEMBER "${fatal_json}" ${index})
    string(JSON message GET "${fatal_json}" "${key}")
    string(REPLACE "\\" "\\\\" message "${message}")
    string(REPLACE "\"" "\\\"" message "${message}")
    string(REPLACE "\r" "\\r" message "${message}")
    string(REPLACE "\n" "\\n" message "${message}")
    if(key STREQUAL "unknown")
      set(label "default")
    else()
      set(label "case ${key}")
    endif()
    string(APPEND fatal_cases "    ${label}: return \"${message}\";\n")
  endforeach()
  configure_file(unit/fatal_messages.h.in fatal_messages.h @ONLY)
  target_include_directories(runtime_contract PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")
  configure_forge_cxx(runtime_contract)

  # Keep the replacement allocation functions local to the executables that link them.
  add_executable(runtime_process_admission unit/runtime_process_admission.cpp unit/runtime_retirement.cpp
    support/allocation_injection.cpp)
  target_link_libraries(runtime_process_admission PRIVATE forge_runtime)
  configure_forge_cxx(runtime_process_admission)

  # These executables also link their own copy of the host memory backend, whose native calls go
  # to the counted substitutes in native_injection.cpp. The archive's copy is then never linked.
  set(host_memory_source ../runtime/src/platform/darwin/host_memory.cpp)
  # These source properties apply only to the copies built in this directory.
  set_property(SOURCE ${host_memory_source} PROPERTY COMPILE_DEFINITIONS
    mmap=forgeTestMap munmap=forgeTestUnmap sysconf=forgeTestSysconf)

  add_executable(runtime_memory_qualification unit/runtime_memory_qualification.cpp
    unit/runtime_memory_replay.cpp unit/runtime_memory_traces.cpp unit/runtime_service_state.cpp
    support/allocation_injection.cpp support/memory_model.cpp support/memory_trace.cpp
    support/native_injection.cpp ${host_memory_source})
  target_link_libraries(runtime_memory_qualification PRIVATE forge_runtime)
  configure_forge_cxx(runtime_memory_qualification)

  add_executable(runtime_reservation unit/runtime_reservation.cpp support/allocation_injection.cpp
    support/native_injection.cpp ${host_memory_source})
  target_link_libraries(runtime_reservation PRIVATE forge_runtime)
  configure_forge_cxx(runtime_reservation)

  set(wait_source ../runtime/src/platform/darwin/wait.cpp)
  add_executable(runtime_sleep_adapter unit/runtime_sleep_adapter.cpp ${wait_source})
  # These source properties apply only to the copy built in this directory.
  set_property(SOURCE ${wait_source} PROPERTY COMPILE_DEFINITIONS
    sched_yield=forgeTestYield nanosleep=forgeTestNanosleep pause=forgeTestPause)
  target_link_libraries(runtime_sleep_adapter PRIVATE forge_runtime Threads::Threads)
  configure_forge_cxx(runtime_sleep_adapter)

  add_executable(runtime_host_output unit/runtime_host_output.cpp support/allocation_injection.cpp)
  target_link_libraries(runtime_host_output PRIVATE forge_runtime)
  configure_forge_cxx(runtime_host_output)

  add_executable(runtime_startup_contract unit/runtime_startup_contract.cpp ../runtime/src/startup.cpp)
  target_link_libraries(runtime_startup_contract PRIVATE forge_runtime)
  configure_forge_cxx(runtime_startup_contract)

  add_executable(runtime_c_smoke integration/runtime_smoke.c)
  target_link_libraries(runtime_c_smoke PRIVATE forge_runtime)
  configure_forge_native(runtime_c_smoke C c_std_11)

  add_executable(runtime_benchmark EXCLUDE_FROM_ALL benchmarks/runtime_calls.cpp benchmarks/runtime_direct.cpp)
  target_link_libraries(runtime_benchmark PRIVATE forge_runtime)
  configure_forge_cxx(runtime_benchmark)
  # Keep the direct baseline in a separate translation unit from the timed loop.
  set_target_properties(runtime_benchmark PROPERTIES UNITY_BUILD OFF INTERPROCEDURAL_OPTIMIZATION OFF)
  foreach(config IN LISTS CMAKE_CONFIGURATION_TYPES CMAKE_BUILD_TYPE)
    string(TOUPPER "${config}" upper_config)
    set_property(TARGET runtime_benchmark PROPERTY INTERPROCEDURAL_OPTIMIZATION_${upper_config} OFF)
  endforeach()

  # MEM.1b.1 resolver and region-cache research harness. It is informational: neither target
  # is built by default or registered with CTest. The statistics build counts cache events,
  # and the timing build compiles the counters out. Miss paths stay in their own translation
  # unit without LTO, so timed loops reach them through an ordinary call.
  set(region_cache_sources benchmarks/region_cache/address_space.cpp
    benchmarks/region_cache/candidates.cpp benchmarks/region_cache/fast_paths.cpp
    benchmarks/region_cache/main.cpp benchmarks/region_cache/oracle.cpp
    benchmarks/region_cache/production.cpp benchmarks/region_cache/timing.cpp
    benchmarks/region_cache/traces.cpp benchmarks/region_cache/verify.cpp)
  foreach(target region_cache_bench region_cache_stats)
    add_executable(${target} EXCLUDE_FROM_ALL ${region_cache_sources})
    target_link_libraries(${target} PRIVATE forge_runtime)
    configure_forge_cxx(${target})
    # Hidden visibility keeps weak template instantiations unexported, so out-of-line calls are
    # direct branches like the call to the statically linked production resolver, not stubs.
    set_target_properties(${target} PROPERTIES UNITY_BUILD OFF INTERPROCEDURAL_OPTIMIZATION OFF
      CXX_VISIBILITY_PRESET hidden VISIBILITY_INLINES_HIDDEN ON)
    foreach(config IN LISTS CMAKE_CONFIGURATION_TYPES CMAKE_BUILD_TYPE)
      string(TOUPPER "${config}" upper_config)
      set_property(TARGET ${target} PROPERTY INTERPROCEDURAL_OPTIMIZATION_${upper_config} OFF)
    endforeach()
  endforeach()
  target_compile_definitions(region_cache_stats PRIVATE FORGE_REGION_CACHE_STATS)

  # MEM.1b.2 backing-storage research harness. It is informational: the target is not built
  # by default or registered with CTest. Stores stay in their own translation units without
  # LTO, so every candidate is reached through the same out-of-line store interface.
  add_executable(backing_storage_bench EXCLUDE_FROM_ALL
    benchmarks/backing_storage/allocation_failure.cpp
    benchmarks/backing_storage/arena_store.cpp benchmarks/backing_storage/candidates.cpp
    benchmarks/backing_storage/chunk_store.cpp benchmarks/backing_storage/guest_space.cpp
    benchmarks/backing_storage/host_memory.cpp benchmarks/backing_storage/main.cpp
    benchmarks/backing_storage/measure.cpp benchmarks/backing_storage/page_runs.cpp
    benchmarks/backing_storage/range_store.cpp benchmarks/backing_storage/reference_model.cpp
    benchmarks/backing_storage/traces.cpp benchmarks/backing_storage/verify.cpp
    benchmarks/backing_storage/workloads.cpp)
  target_link_libraries(backing_storage_bench PRIVATE forge_runtime)
  configure_forge_cxx(backing_storage_bench)
  set_target_properties(backing_storage_bench PROPERTIES UNITY_BUILD OFF
    INTERPROCEDURAL_OPTIMIZATION OFF)
  foreach(config IN LISTS CMAKE_CONFIGURATION_TYPES CMAKE_BUILD_TYPE)
    string(TOUPPER "${config}" upper_config)
    set_property(TARGET backing_storage_bench
      PROPERTY INTERPROCEDURAL_OPTIMIZATION_${upper_config} OFF)
  endforeach()

  if(BUILD_TESTING)
    add_test(NAME runtime_contract COMMAND runtime_contract)
    add_test(NAME runtime_process_admission COMMAND runtime_process_admission)
    add_test(NAME runtime_memory_qualification COMMAND runtime_memory_qualification
      "${CMAKE_CURRENT_SOURCE_DIR}/unit/memory_traces")
    add_test(NAME runtime_sleep_adapter COMMAND runtime_sleep_adapter)
    add_test(NAME runtime_reservation COMMAND runtime_reservation)
    add_test(NAME runtime_host_output COMMAND runtime_host_output)
    add_test(NAME runtime_startup_contract COMMAND runtime_startup_contract)
    set_tests_properties(runtime_contract runtime_process_admission runtime_sleep_adapter
      runtime_reservation runtime_host_output runtime_startup_contract PROPERTIES TIMEOUT 60)
    # Measured at 7 s in Debug and 28 s with ASan and UBSan on an Apple M2 Max host.
    set_tests_properties(runtime_memory_qualification PROPERTIES TIMEOUT 120)
    add_test(NAME runtime_c_smoke COMMAND runtime_c_smoke)
  else()
    set_target_properties(runtime_contract runtime_process_admission runtime_memory_qualification
      runtime_sleep_adapter runtime_reservation runtime_host_output runtime_startup_contract
      runtime_c_smoke PROPERTIES EXCLUDE_FROM_ALL ON)
  endif()

  # Core-only and standalone runtime builds can use a reduced LLVM tool package.
  function(find_optional_arm64_tools directory)
    foreach(tool opt llc)
      execute_process(COMMAND "${directory}/${tool}" --version RESULT_VARIABLE result
        OUTPUT_VARIABLE banner ERROR_QUIET)
      if(NOT result STREQUAL "0" OR NOT banner MATCHES "LLVM version (23[.][0-9]+[.][0-9]+)([ \r\n]|$)")
        message(STATUS "Omitting optional ARM64 tests: expected a runnable LLVM 23 ${tool} in ${directory}")
        return()
      endif()
      set(${tool}_version "${CMAKE_MATCH_1}")
    endforeach()
    if(NOT opt_version STREQUAL llc_version OR NOT banner MATCHES "[ \t]aarch64[ \t]+-")
      message(STATUS "Omitting optional ARM64 tests: opt and ARM64-capable llc must have matching versions")
      return()
    endif()
    set(optional_opt "${directory}/opt" PARENT_SCOPE)
    set(optional_llc "${directory}/llc" PARENT_SCOPE)
  endfunction()

  if(BUILD_TESTING AND FORGE_RUNTIME_ONLY AND FORGE_RUNTIME_IR_TOOLS_DIR)
    find_optional_arm64_tools("${FORGE_RUNTIME_IR_TOOLS_DIR}")
  elseif(BUILD_TESTING AND NOT FORGE_RUNTIME_ONLY AND NOT FORGE_BUILD_CLI)
    find_optional_arm64_tools("${llvm_bin}")
  endif()

  function(add_runtime_ir_smoke)
    if(FORGE_RUNTIME_ONLY OR NOT FORGE_BUILD_CLI)
      if(NOT optional_llc)
        return()
      endif()
      set(opt "${optional_opt}")
      set(llc "${optional_llc}")
    else()
      forge_llvm_tool(opt)
      forge_llvm_tool(llc)
    endif()
    set(runtime_ir "${CMAKE_CURRENT_SOURCE_DIR}/integration/runtime_smoke.ll")
    set(runtime_obj "${CMAKE_CURRENT_BINARY_DIR}/runtime-ir/$<CONFIG>/runtime_smoke.o")
    add_custom_command(OUTPUT "${runtime_obj}"
      COMMAND "${CMAKE_COMMAND}" -E make_directory "${CMAKE_CURRENT_BINARY_DIR}/runtime-ir/$<CONFIG>"
      COMMAND "${opt}" -passes=verify -disable-output "${runtime_ir}"
      COMMAND "${llc}" -filetype=obj "${runtime_ir}" -o "${runtime_obj}"
      DEPENDS "${runtime_ir}" "${opt}" "${llc}" VERBATIM)
    add_custom_target(runtime_ir_object DEPENDS "${runtime_obj}")
    add_executable(runtime_ir_smoke integration/runtime_ir_driver.c)
    add_dependencies(runtime_ir_smoke runtime_ir_object)
    target_link_libraries(runtime_ir_smoke PRIVATE "${runtime_obj}" forge_runtime)
    configure_forge_native(runtime_ir_smoke C c_std_11)
    add_test(NAME runtime_ir_smoke COMMAND runtime_ir_smoke)
  endfunction()

  set(runtime_arch "${CMAKE_OSX_ARCHITECTURES}")
  if(NOT runtime_arch)
    set(runtime_arch "${CMAKE_SYSTEM_PROCESSOR}")
  endif()
  if(BUILD_TESTING AND CMAKE_SYSTEM_NAME STREQUAL "Darwin" AND NOT CMAKE_CROSSCOMPILING AND
     CMAKE_HOST_SYSTEM_PROCESSOR STREQUAL "arm64" AND runtime_arch STREQUAL "arm64")
    add_runtime_ir_smoke()
  endif()
  if(CMAKE_EXPORT_COMPILE_COMMANDS AND NOT TARGET runtime_ir_smoke)
    # Supply a real C compile command for the driver even on a host without the IR tools.
    add_library(runtime_ir_driver OBJECT EXCLUDE_FROM_ALL integration/runtime_ir_driver.c)
    target_link_libraries(runtime_ir_driver PRIVATE forge_runtime)
    configure_forge_native(runtime_ir_driver C c_std_11)
  endif()
endif()
if(FORGE_RUNTIME_ONLY)
  return()
endif()

add_library(forge_native_harness OBJECT support/native_harness.cpp)
configure_forge_cxx(forge_native_harness)
if(BUILD_TESTING OR CMAKE_EXPORT_COMPILE_COMMANDS)
  add_library(register_state_harness OBJECT support/register_state.cpp)
  configure_forge_cxx(register_state_harness)
  if(APPLE)
    set_target_properties(register_state_harness PROPERTIES OSX_ARCHITECTURES arm64)
    add_library(checked_memory_harness OBJECT support/checked_memory.cpp)
    target_link_libraries(checked_memory_harness PRIVATE forge_runtime)
    configure_forge_cxx(checked_memory_harness)
    set_target_properties(checked_memory_harness PROPERTIES OSX_ARCHITECTURES arm64)
    add_library(abi_service_harness OBJECT support/abi_services.cpp)
    target_link_libraries(abi_service_harness PRIVATE forge_runtime)
    configure_forge_cxx(abi_service_harness)
    set_target_properties(abi_service_harness PROPERTIES OSX_ARCHITECTURES arm64)
    add_library(string_service_harness OBJECT support/string_service.cpp)
    target_link_libraries(string_service_harness PRIVATE forge_runtime)
    configure_forge_cxx(string_service_harness)
    set_target_properties(string_service_harness PROPERTIES OSX_ARCHITECTURES arm64)
    add_library(process_harness OBJECT support/process.cpp)
    target_link_libraries(process_harness PRIVATE forge_runtime)
    configure_forge_cxx(process_harness)
    set_target_properties(process_harness PROPERTIES OSX_ARCHITECTURES arm64)
    add_executable(invalid_artifact support/invalid_artifact.c)
    target_link_libraries(invalid_artifact PRIVATE forge_startup)
    configure_forge_native(invalid_artifact C c_std_11)
  endif()
endif()
if(APPLE)
  set_target_properties(forge_native_harness PROPERTIES OSX_ARCHITECTURES arm64)
endif()
if(DEFINED FORGE_DIFFERENTIAL_IR OR DEFINED FORGE_DIFFERENTIAL_CASES OR CMAKE_EXPORT_COMPILE_COMMANDS)
  add_library(workspace OBJECT EXCLUDE_FROM_ALL support/workspace.cpp)
  target_link_libraries(workspace PRIVATE forge_runtime)
  add_library(runtime_pairs OBJECT EXCLUDE_FROM_ALL support/runtime_pairs.cpp)
  target_link_libraries(runtime_pairs PRIVATE forge_runtime)
  foreach(harness decimal_pairs calculate_pairs)
    add_library(${harness} OBJECT EXCLUDE_FROM_ALL support/decimal_pairs.cpp)
  endforeach()
  foreach(harness decimal_pairs calculate_pairs runtime_pairs workspace)
    configure_forge_cxx(${harness})
    if(APPLE)
      set_target_properties(${harness} PROPERTIES OSX_ARCHITECTURES arm64)
    endif()
  endforeach()
  target_compile_definitions(calculate_pairs PRIVATE FORGE_CALCULATE_PAIRS)
endif()
if(DEFINED FORGE_DIFFERENTIAL_IR OR DEFINED FORGE_DIFFERENTIAL_CASES)
  if(NOT APPLE)
    message(FATAL_ERROR "Differential harness compilation requires macOS")
  endif()
  forge_llvm_tool(opt)
  forge_llvm_tool(llc)

  if(DEFINED FORGE_DIFFERENTIAL_CASES)
    # Record the actual tools and reusable products of this configured graph.
    # Object locations differ between Makefiles, Ninja and multi-config Xcode.
    execute_process(COMMAND xcrun --sdk "${executable_sdk}" --show-sdk-path
      OUTPUT_VARIABLE sdk_path OUTPUT_STRIP_TRAILING_WHITESPACE COMMAND_ERROR_IS_FATAL ANY)
    set(shared_inputs "${sdk_path}/SDKSettings.plist\n${CMAKE_AR}\n${CMAKE_RANLIB}\n${CMAKE_COMMAND}\n${CMAKE_CXX_COMPILER}\n${CMAKE_LINKER}\n${opt}\n${llc}")
    foreach(tool clang ld)
      execute_process(COMMAND xcrun --find ${tool}
        OUTPUT_VARIABLE selected_tool OUTPUT_STRIP_TRAILING_WHITESPACE COMMAND_ERROR_IS_FATAL ANY)
      string(APPEND shared_inputs "\n${selected_tool}")
    endforeach()
    if(IS_ABSOLUTE "${CMAKE_MAKE_PROGRAM}")
      string(APPEND shared_inputs "\n${CMAKE_MAKE_PROGRAM}")
    endif()
    foreach(harness decimal_pairs calculate_pairs runtime_pairs workspace)
      string(APPEND shared_inputs "\n$<JOIN:$<TARGET_OBJECTS:${harness}>,\n>")
    endforeach()
    file(GENERATE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/native-inputs-$<CONFIG>.txt"
      CONTENT "${shared_inputs}\n$<TARGET_FILE:forge_runtime>\n")
  endif()

  function(add_differential_variant target harness ir variant output)
    set(object "${output}/tests/lifted.o")
    set(input_ir "${ir}")
    if(variant STREQUAL "o2")
      set(input_ir "${output}/tests/optimized.ll")
      get_filename_component(ir_directory "${ir}" DIRECTORY)
      get_filename_component(ir_name "${ir}" NAME)
      add_custom_command(OUTPUT "${input_ir}"
        COMMAND "${CMAKE_COMMAND}" -E make_directory "${output}/tests"
        COMMAND "${opt}" -passes=verify -disable-output "${ir_name}"
        COMMAND "${opt}" "-passes=default<O2>" -S "${ir_name}" -o "${input_ir}"
        WORKING_DIRECTORY "${ir_directory}"
        DEPENDS "${ir}" VERBATIM)
    elseif(NOT variant STREQUAL "baseline")
      message(FATAL_ERROR "Select baseline or o2 for the differential IR variant")
    endif()
    add_custom_command(OUTPUT "${object}"
      COMMAND "${CMAKE_COMMAND}" -E make_directory "${output}/tests"
      COMMAND "${opt}" -passes=verify -disable-output "${input_ir}"
      COMMAND "${llc}" -filetype=obj "${input_ir}" -o "${object}"
      DEPENDS "${input_ir}" VERBATIM)
    # A single build can fail either before or after all object prerequisites finish.
    add_custom_target(${target}_objects
      COMMAND "${CMAKE_COMMAND}" -E touch "${output}/tests/objects.ready"
      DEPENDS "${object}" VERBATIM)
    add_dependencies(${target}_objects ${harness})
    add_executable(${target} EXCLUDE_FROM_ALL $<TARGET_OBJECTS:${harness}>)
    if(XCODE)
      target_sources(${target} PRIVATE "${CMAKE_CURRENT_BINARY_DIR}/differential_link.cpp")
    endif()
    add_dependencies(${target} ${target}_objects)
    target_link_libraries(${target} PRIVATE "${object}")
    if(harness STREQUAL "runtime_pairs" OR harness STREQUAL "workspace")
      target_link_libraries(${target} PRIVATE forge_runtime)
    endif()
    target_link_options(${target} PRIVATE ${sanitizer_link_flags})
    set_target_properties(${target} PROPERTIES OSX_ARCHITECTURES arm64
      OUTPUT_NAME "differential_${harness}" RUNTIME_OUTPUT_DIRECTORY "$<1:${output}/bin>")
  endfunction()

  if(XCODE)
    # Xcode needs a compilable source to link an executable.
    file(GENERATE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/differential_link.cpp" CONTENT "// Xcode link source.\n")
  endif()
  if(DEFINED FORGE_DIFFERENTIAL_CASES)
    foreach(entry IN LISTS FORGE_DIFFERENTIAL_CASES)
      if(NOT entry MATCHES "^([a-z][a-z0-9_]*)/([a-z][a-z0-9_]*):([a-z][a-z0-9_]*)$")
        message(FATAL_ERROR "Invalid differential case: ${entry}")
      endif()
      set(case_dir "${FORGE_DIFFERENTIAL_OUTPUT}/${CMAKE_MATCH_1}/${CMAKE_MATCH_2}")
      set(harness "${CMAKE_MATCH_3}")
      set(target_prefix "diff-${CMAKE_MATCH_1}-${CMAKE_MATCH_2}")
      foreach(variant baseline o2)
        add_differential_variant("${target_prefix}-${variant}" "${harness}" "${case_dir}/generated/lifted.ll"
          "${variant}" "${case_dir}/${variant}/native")
      endforeach()
    endforeach()
  else()
    if(NOT DEFINED FORGE_DIFFERENTIAL_VARIANT)
      set(FORGE_DIFFERENTIAL_VARIANT baseline)
    endif()
    if(NOT DEFINED FORGE_DIFFERENTIAL_HARNESS)
      set(FORGE_DIFFERENTIAL_HARNESS decimal_pairs)
    endif()
    add_differential_variant("differential_${FORGE_DIFFERENTIAL_HARNESS}" "${FORGE_DIFFERENTIAL_HARNESS}"
      "${FORGE_DIFFERENTIAL_IR}" "${FORGE_DIFFERENTIAL_VARIANT}" "${CMAKE_BINARY_DIR}")
  endif()
endif()
if(BUILD_TESTING OR CMAKE_EXPORT_COMPILE_COMMANDS)
  add_executable(integer_semantics unit/integer.cpp)
  add_executable(imul_contract unit/imul.cpp)
  add_executable(memory_operand_contract unit/memory_operands.cpp)
  add_executable(asm_info_lifetime unit/asm_info.cpp)
  add_executable(input_lifetime unit/input.cpp)
  add_executable(executable_contract unit/executable.cpp)
  add_executable(backend_lifetime unit/backend_lifetime.cpp support/allocation_injection.cpp)
  if(NOT LLVM_ENABLE_RTTI AND CMAKE_CXX_COMPILER_ID MATCHES "^(AppleClang|Clang|GNU)$")
    # The destruction observer subclasses LLVM's CallbackVH; match its library's RTTI ABI.
    target_compile_options(backend_lifetime PRIVATE -fno-rtti)
  endif()
  add_executable(native_abi_contract unit/native_abi.cpp)
  add_executable(target_contract unit/target.cpp)
  if(APPLE AND (CMAKE_SYSTEM_PROCESSOR MATCHES "^(arm64|aarch64)$" OR CMAKE_OSX_ARCHITECTURES STREQUAL "arm64"))
    target_sources(native_abi_contract PRIVATE ../runtime/src/native_contract.cpp)
    target_compile_definitions(native_abi_contract PRIVATE FORGE_TEST_NATIVE_ABI=1
      FORGE_NATIVE_CONTRACT_SYMBOL=forge_test_native_contract)
    target_include_directories(native_abi_contract PRIVATE "${FORGE_NATIVE_GENERATED_INCLUDE}")
    target_compile_options(native_abi_contract PRIVATE "-mcpu=${FORGE_NATIVE_TARGET_CPU}")
  endif()
  add_executable(recovery_contract unit/recovery.cpp)
  target_include_directories(recovery_contract PRIVATE ../runtime/include)
  add_executable(lift_contract unit/lift.cpp)
  target_link_libraries(lift_contract PRIVATE LLVMAnalysis LLVMAsmParser)
  add_executable(lift_command unit/lift_command.cpp
    ../cli/src/commands/lift_execution.cpp ../cli/src/analysis_input.cpp ../cli/src/diagnostic.cpp)
  target_include_directories(lift_command PRIVATE ../cli/src)
  # BUILD.0 research driver; only explicitly requested experiments build it.
  add_executable(compilation_scalability_driver EXCLUDE_FROM_ALL
    benchmarks/compilation/driver.cpp ../cli/src/analysis_input.cpp)
  target_include_directories(compilation_scalability_driver PRIVATE ../cli/src)
  target_link_libraries(compilation_scalability_driver PRIVATE forge_core)
  configure_forge_cxx(compilation_scalability_driver)
  set_target_properties(integer_semantics lift_contract PROPERTIES LINK_LIBRARIES_STRATEGY REORDER_FREELY)
  target_link_libraries(integer_semantics PRIVATE LLVMAnalysis)
  foreach(target integer_semantics imul_contract memory_operand_contract asm_info_lifetime input_lifetime executable_contract backend_lifetime native_abi_contract target_contract recovery_contract lift_contract lift_command)
    target_link_libraries(${target} PRIVATE forge_core)
    configure_forge_cxx(${target})
  endforeach()
  if(BUILD_TESTING)
    add_test(NAME integer_semantics COMMAND integer_semantics)
    add_test(NAME asm_info_lifetime COMMAND asm_info_lifetime)
    add_test(NAME native_abi_contract COMMAND native_abi_contract "${PROJECT_BINARY_DIR}/fixtures/$<CONFIG>")
  else()
    set_target_properties(integer_semantics imul_contract memory_operand_contract asm_info_lifetime input_lifetime executable_contract backend_lifetime native_abi_contract target_contract recovery_contract lift_contract lift_command register_state_harness PROPERTIES EXCLUDE_FROM_ALL ON)
  endif()
endif()
if(NOT BUILD_TESTING)
  set_target_properties(forge_native_harness PROPERTIES EXCLUDE_FROM_ALL ON)
  return()
endif()

find_package(Python3 3.9 REQUIRED COMPONENTS Interpreter)
add_test(NAME execution_observation COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_execution_observation.py")
set_tests_properties(execution_observation PROPERTIES TIMEOUT 30)
add_test(NAME runtime_target_profile COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_runtime_target.py"
  "${PROJECT_SOURCE_DIR}" "${CMAKE_COMMAND}")
set_tests_properties(runtime_target_profile PROPERTIES TIMEOUT 30)
add_test(NAME compilation_scalability_harness COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/compilation/test_harness.py")
add_test(NAME compilation_scalability_summary COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/compilation/test_summary.py" -v)
add_test(NAME compilation_lifetime_evidence COMMAND "${Python3_EXECUTABLE}" -B
  "${PROJECT_SOURCE_DIR}/docs/research/compilation-backend-lifetimes/test_replay.py")
add_test(NAME compilation_ir_evidence COMMAND "${Python3_EXECUTABLE}" -B
  "${PROJECT_SOURCE_DIR}/docs/research/compilation-backend-lifetimes/followup-validation/test_ir_replay.py")
set_tests_properties(compilation_scalability_harness compilation_scalability_summary
  compilation_lifetime_evidence compilation_ir_evidence PROPERTIES TIMEOUT 30)
# The summary includes hundreds of evidence mutations and short-lived Git/Python
# children. Keep its unchanged watchdog independent of native build/ASan load.
set_tests_properties(compilation_scalability_summary PROPERTIES RUN_SERIAL TRUE)
add_test(NAME windows_fixture_manifests COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/manifests.py")
add_test(NAME windows_fixture_manifest_validation COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/test_manifests.py")
add_test(NAME windows_fixture_shape COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/test_fixture_shape.py")
add_test(NAME windows_reference_runner COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/reference/test_runner.py")
add_test(NAME windows_provider_pair_reference COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/reference/test_provider_pair.py")
add_test(NAME windows_fatal_reference COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/reference/test_amsg_exit.py")
# Real child processes; the deadline cases take about two seconds each.
add_test(NAME windows_reference_lifecycle COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/reference/test_lifecycle.py")
set_tests_properties(windows_reference_lifecycle PROPERTIES TIMEOUT 120)
add_test(NAME windows_reference_reliability COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/reference/test_reliability.py")
add_test(NAME windows_reference_symbolize COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/reference/test_symbolize.py")
add_test(NAME windows_entry_lifecycle COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/reference/test_entry_lifecycle.py")
# The unchanged CI.4c lifecycle observer, built for the host against scripted Win32
# results, so its failure, cleanup and handle-release paths run deterministically.
add_executable(entry_lifecycle_observer_fake
  differential/reference/entry-lifecycle/observe_fake.c)
configure_forge_native(entry_lifecycle_observer_fake C c_std_11)
target_link_options(entry_lifecycle_observer_fake PRIVATE ${sanitizer_link_flags})
add_test(NAME entry_lifecycle_observer COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/reference/test_entry_lifecycle.py"
  --observer-fake "$<TARGET_FILE:entry_lifecycle_observer_fake>")
add_test(NAME windows_differential_runner COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/test_differential.py")
add_test(NAME differential_coverage COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/test_coverage.py")
# Structural qualification checks are hermetic: no native guest execution or
# historical Git objects are needed. Full retained-evidence inspection is opt-in.
add_test(NAME instruction_qualification COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/qualification.py" --structural-only)
add_test(NAME instruction_qualification_validation COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/test_qualification.py")
add_test(NAME instruction_qualification_evidence COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/test_qualification_evidence.py")
add_test(NAME unicorn_reference_reset COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_unicorn_reference.py")
set_tests_properties(unicorn_reference_reset PROPERTIES SKIP_RETURN_CODE 77 TIMEOUT 60)
add_test(NAME architectural_observations COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/test_architectural_observations.py")
set_tests_properties(architectural_observations PROPERTIES TIMEOUT 60)

add_test(NAME workspace_observations COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/test_workspace.py")
set_tests_properties(workspace_observations PROPERTIES TIMEOUT 30)

add_test(NAME workspace_reference COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/test_workspace_reference.py")
set_tests_properties(workspace_reference PROPERTIES TIMEOUT 60)

add_test(NAME imul_reference COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/test_imul_reference.py")
set_tests_properties(imul_reference PROPERTIES TIMEOUT 60)
add_test(NAME memory_operand_observations COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/test_memory_operand_observations.py")
set_tests_properties(memory_operand_observations PROPERTIES TIMEOUT 60)
add_test(NAME imul_observations COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/test_imul_observations.py")
set_tests_properties(imul_observations PROPERTIES TIMEOUT 60)
add_test(NAME sequence_observations COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/differential/test_sequence_observations.py")
set_tests_properties(sequence_observations PROPERTIES TIMEOUT 60)
add_test(NAME independent_cpu_reference COMMAND "${Python3_EXECUTABLE}" -B
  "${PROJECT_SOURCE_DIR}/docs/research/guest-instruction-qualification/test_independent_reference.py")
set_tests_properties(independent_cpu_reference PROPERTIES SKIP_RETURN_CODE 77 TIMEOUT 60)
# Historical evidence binding uses throwaway Git repositories. Retained-evidence mutations
# also run when the checkout holds the recorded RTP.2a revisions, and are skipped otherwise.
add_test(NAME research_evidence COMMAND "${Python3_EXECUTABLE}" -B
  "${PROJECT_SOURCE_DIR}/docs/research/test_evidence_revisions.py")
# RTP.4a.0 raw-field replay and its mutations need no history. Its integrity checks run
# when the checkout holds the recorded provider-pair revisions, and are skipped otherwise.
add_test(NAME provider_pair_evidence COMMAND "${Python3_EXECUTABLE}" -B
  "${PROJECT_SOURCE_DIR}/docs/research/multi-image-reference-qualification/test_validate_evidence.py")
# CI.4 incident, scan and reproduction counts are recomputed from the retained files.
add_test(NAME reference_reliability_evidence COMMAND "${Python3_EXECUTABLE}" -B
  "${PROJECT_SOURCE_DIR}/docs/research/reference-process-reliability/test_validate_evidence.py")
# CI.4c lifecycle experiments are re-derived from raw evidence at their recorded research
# revisions, in throwaway Git repositories; imports never overwrite retained evidence.
add_test(NAME entry_lifecycle_evidence COMMAND "${Python3_EXECUTABLE}" -B
  "${PROJECT_SOURCE_DIR}/docs/research/entry-lifecycle/test_validate_evidence.py")
foreach(tool llvm-mc lld-link llvm-dlltool clang)
  forge_llvm_tool("${tool}")
endforeach()
# llvm-readobj is the provider-pair shape oracle. A core build may select an LLVM
# package without it. The generator then publishes no provider-pair facts.
set(fixture_oracle "")
if(FORGE_BUILD_CLI OR EXISTS "${llvm_bin}/llvm-readobj")
  forge_llvm_tool(llvm-readobj)
  set(fixture_oracle --readobj "${llvm-readobj}")
endif()
set(build_test_toolchain "")
if(FORGE_BUILD_CLI)
  get_filename_component(build_test_toolchain "${CMAKE_TOOLCHAIN_FILE}" ABSOLUTE BASE_DIR "${PROJECT_BINARY_DIR}")
endif()
# These tests create independent ordinary builds. Keep them outside the
# reservation, including for a standard-layout private source projection.
set(nested_test_root "${FORGE_BUILD_ROOT}/tmp")
if(EXISTS "${PROJECT_BINARY_DIR}/.forge-ctest-managed")
  set(nested_test_root "$ENV{TMPDIR}")
  if(NOT IS_ABSOLUTE "${nested_test_root}" OR NOT IS_DIRECTORY "${nested_test_root}")
    message(FATAL_ERROR "Managed builds require a private absolute TMPDIR for nested tests.")
  endif()
endif()
set(nested_build_slots 2)
set(build_test_args
  "${PROJECT_SOURCE_DIR}" "${CMAKE_COMMAND}" "${LLVM_DIR}" "${llvm_bin}" "${nested_test_root}"
  "$<BOOL:${FORGE_BUILD_CLI}>" "$<1:${build_test_toolchain}>" "$<CONFIG>" "${CMAKE_GENERATOR}"
  "$<TARGET_EXISTS:runtime_ir_smoke>" "${PROJECT_BINARY_DIR}/fixtures/$<CONFIG>")
add_test(NAME build_config COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_build.py" build ${build_test_args} "${nested_build_slots}")
set_tests_properties(build_config PROPERTIES PROCESSORS "${nested_build_slots}")
# Pass only the configured ccache executable. The child deliberately clears
# arbitrary parent CMAKE_ARGS and owns its generator, flags, tools and outputs.
set(build_test_ccache "")
list(LENGTH CMAKE_CXX_COMPILER_LAUNCHER launcher_length)
if(launcher_length EQUAL 1 AND IS_ABSOLUTE "${CMAKE_CXX_COMPILER_LAUNCHER}" AND
   CMAKE_CXX_COMPILER_LAUNCHER MATCHES "/ccache$")
  set(build_test_ccache "${CMAKE_CXX_COMPILER_LAUNCHER}")
endif()
set_property(TEST build_config APPEND PROPERTY ENVIRONMENT "FORGE_TEST_CCACHE=${build_test_ccache}")
if(FORGE_BUILD_CLI)
  # Provisioning is serial except for two single-object clean probes. Bound
  # child builds to the single CTest slot this suite reserves.
  add_test(NAME build_provisioning COMMAND "${Python3_EXECUTABLE}" -B
    "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_build.py" provisioning ${build_test_args} "1")
  set_tests_properties(build_provisioning PROPERTIES SKIP_RETURN_CODE 77 PROCESSORS 1)
endif()
if(llvm_version STREQUAL "23.1.5" AND EXISTS "${llvm_bin}/clang-format" AND EXISTS "${llvm_bin}/clang-tidy")
  add_test(NAME cpp_style COMMAND "${Python3_EXECUTABLE}" -B
    "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_style.py" "${PROJECT_SOURCE_DIR}" "${llvm_bin}" "${nested_test_root}")
endif()
# Nested ordinary builds must not inherit an enclosing trial's reserved output.
if(EXISTS "${PROJECT_BINARY_DIR}/.forge-ctest-managed" OR "$ENV{FORGE_QUALIFICATION_TRIAL}" STREQUAL "1")
  foreach(child build_config build_provisioning cpp_style)
    if(TEST ${child})
      set_property(TEST ${child} APPEND PROPERTY ENVIRONMENT
        "FORGE_MEMORY_EVENT_EVIDENCE=" "FORGE_MEMORY_EVENT_CONFIGURATION=")
    endif()
  endforeach()
endif()
set(fixtures "${PROJECT_BINARY_DIR}/fixtures/$<CONFIG>")
add_test(NAME fixtures COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/fixtures/generate.py" "${fixtures}"
  --mc "${llvm-mc}" --link "${lld-link}" --dlltool "${llvm-dlltool}" --clang "${clang}" ${fixture_oracle})
set_tests_properties(fixtures PROPERTIES FIXTURES_SETUP pe_images)
set_tests_properties(build_config PROPERTIES FIXTURES_REQUIRED pe_images)
if(FORGE_CONAN_PRESET STREQUAL "dev")
  # Keep the two slots needed by build_config available when its PE inputs
  # finish. Otherwise one-slot jobs can defer the longest Dev test for minutes.
  set_tests_properties(fixtures PROPERTIES COST 8 PROCESSORS "${nested_build_slots}")
  set_tests_properties(build_config PROPERTIES COST 350)
endif()
add_test(NAME reference_process_exit COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_reference_entry.py" "${fixtures}")
set_tests_properties(reference_process_exit PROPERTIES FIXTURES_REQUIRED pe_images TIMEOUT 60)
set(provider_pair_test "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_provider_pair.py")
if(fixture_oracle)
  add_test(NAME provider_pair_shape COMMAND "${Python3_EXECUTABLE}" -B "${provider_pair_test}" shape
    "${fixtures}" "${llvm-readobj}")
  set_tests_properties(provider_pair_shape PROPERTIES FIXTURES_REQUIRED pe_images TIMEOUT 90)
endif()
add_test(NAME input_lifetime COMMAND input_lifetime "${fixtures}/minimal.exe")
add_test(NAME memory_operand_contract COMMAND memory_operand_contract "${fixtures}/memory-operands.exe")
set_tests_properties(memory_operand_contract PROPERTIES FIXTURES_REQUIRED pe_images TIMEOUT 60)
add_test(NAME imul_contract COMMAND imul_contract "${fixtures}/imul.exe")
set_tests_properties(imul_contract PROPERTIES FIXTURES_REQUIRED pe_images TIMEOUT 60)
add_test(NAME recovery_contract COMMAND recovery_contract "${fixtures}/stack.exe" "${fixtures}/leaves.exe"
  "${fixtures}/jump.exe" "${fixtures}/indirect.exe" "${fixtures}/last-error.exe" "${fixtures}/executable-noreturn.exe"
  "${fixtures}/crt-initterm.exe" "${fixtures}/executable-bounded-call.exe"
  "${fixtures}/executable-forward-call.exe" "${fixtures}/executable-call-input-limits.exe"
  "${fixtures}/executable-cursor-call.exe")
add_test(NAME lift_contract COMMAND lift_contract "${fixtures}/add.exe" "${fixtures}/cfg.exe"
  "${fixtures}/image.exe" "${fixtures}/stack.exe")
add_test(NAME lift_command COMMAND lift_command "${fixtures}/add.exe")
add_test(NAME target_contract COMMAND target_contract "${fixtures}/add.exe")
add_test(NAME backend_lifetime COMMAND backend_lifetime "${fixtures}/executable-return.exe")
set_tests_properties(input_lifetime recovery_contract lift_contract lift_command backend_lifetime native_abi_contract target_contract PROPERTIES FIXTURES_REQUIRED pe_images)
set_tests_properties(backend_lifetime PROPERTIES TIMEOUT 30)
forge_llvm_tool(llvm-ar)
add_test(NAME native_archive_contract COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_native_target.py" "$<TARGET_FILE:target_contract>"
  "${clang}" "${llvm-ar}" "${PROJECT_SOURCE_DIR}" "${FORGE_NATIVE_GENERATED_INCLUDE}")
set_tests_properties(native_archive_contract PROPERTIES TIMEOUT 90)
set(executable_test "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_executable.py")
add_test(NAME executable_contract COMMAND "${Python3_EXECUTABLE}" -B "${executable_test}" compiler
  "${fixtures}" "$<TARGET_FILE:executable_contract>")
set_tests_properties(executable_contract PROPERTIES FIXTURES_REQUIRED pe_images TIMEOUT 90)
if(FORGE_BUILD_CLI)
  foreach(tool llvm-readobj opt llc)
    forge_llvm_tool("${tool}")
  endforeach()
  set(object_tools "${opt}" "${llc}" "${llvm-readobj}")
elseif(optional_llc)
  execute_process(COMMAND "${llvm_bin}/llvm-readobj" --version RESULT_VARIABLE result OUTPUT_QUIET ERROR_QUIET)
  if(result STREQUAL "0")
    set(object_tools "${optional_opt}" "${optional_llc}" "${llvm_bin}/llvm-readobj")
  endif()
endif()
if(object_tools)
  add_test(NAME executable_object COMMAND "${Python3_EXECUTABLE}" -B "${executable_test}" object
    "${fixtures}" "$<TARGET_FILE:executable_contract>" ${object_tools})
  set_tests_properties(executable_object PROPERTIES FIXTURES_REQUIRED pe_images TIMEOUT 90)
endif()
if(NOT FORGE_BUILD_CLI)
  return()
endif()
add_test(NAME executable_readiness COMMAND "${Python3_EXECUTABLE}" -B
  "${executable_test}" readiness "${fixtures}" "$<TARGET_FILE:forge>")
set_tests_properties(executable_readiness PROPERTIES FIXTURES_REQUIRED pe_images TIMEOUT 90)
foreach(suite metadata dependencies malformed cli discovery guest_imports)
  set(script test_inspect.py)
  if(suite STREQUAL "discovery")
    set(script test_functions.py)
  elseif(suite STREQUAL "guest_imports")
    set(script test_imports.py)
  endif()
  add_test(NAME ${suite} COMMAND "${Python3_EXECUTABLE}" -B
    "${CMAKE_CURRENT_SOURCE_DIR}/integration/${script}" ${suite}
    "$<TARGET_FILE:forge>" "${fixtures}" "${llvm-readobj}")
  set_tests_properties(${suite} PROPERTIES FIXTURES_REQUIRED pe_images TIMEOUT 90)
endforeach()
# All groups consume the same immutable PE fixture. The lock preserves one
# active lift process while unrelated CTests can use the remaining workers.
foreach(suite lift_general lift_cyclic_state lift_writable_code)
  add_test(NAME ${suite} COMMAND "${Python3_EXECUTABLE}" -B
    "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_functions.py" ${suite}
    "$<TARGET_FILE:forge>" "${fixtures}" "${llvm-readobj}")
  set_tests_properties(${suite} PROPERTIES FIXTURES_REQUIRED pe_images RESOURCE_LOCK lift_cli)
endforeach()
set_tests_properties(lift_general PROPERTIES TIMEOUT 75)
set_tests_properties(lift_cyclic_state PROPERTIES TIMEOUT 55)
set_tests_properties(lift_writable_code PROPERTIES TIMEOUT 50)
set_property(TEST guest_imports APPEND PROPERTY ENVIRONMENT "LLVM_DIR=${LLVM_DIR}")
add_test(NAME provider_pair_boundary COMMAND "${Python3_EXECUTABLE}" -B "${provider_pair_test}" forge
  "$<TARGET_FILE:forge>" "${fixtures}")
set_tests_properties(provider_pair_boundary PROPERTIES FIXTURES_REQUIRED pe_images TIMEOUT 90)
set(harness_linker "${CMAKE_CXX_COMPILER}" ${executable_link_flags})
if(APPLE)
  # A compiler invoked directly by a harness build needs the selected SDK.
  list(PREPEND harness_linker xcrun --sdk "${executable_sdk}")
  list(APPEND harness_linker -arch arm64)
endif()
foreach(mode codegen native differential)
  add_test(NAME ${mode} COMMAND "${Python3_EXECUTABLE}" -B
    "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_native.py" ${mode} "$<TARGET_FILE:forge>" "${fixtures}"
    "${opt}" "${llc}" "${llvm-readobj}" "$<TARGET_OBJECTS:forge_native_harness>" ${harness_linker})
  set_tests_properties(${mode} PROPERTIES FIXTURES_REQUIRED pe_images SKIP_RETURN_CODE 77 TIMEOUT 180)
endforeach()

if(APPLE)
  foreach(suite native_executable native_console)
    add_test(NAME ${suite} COMMAND "${Python3_EXECUTABLE}" -B
      "${executable_test}" ${suite} "${fixtures}" "$<TARGET_FILE:forge>" "$<TARGET_FILE:executable_contract>" "${opt}" "${llc}" "${llvm-readobj}"
      "$<TARGET_FILE:invalid_artifact>" "$<TARGET_OBJECTS:process_harness>"
      "$<TARGET_FILE:forge_startup>" "$<TARGET_FILE:forge_runtime>" "${executable_sdk}" ${executable_link_flags})
    set_tests_properties(${suite} PROPERTIES FIXTURES_REQUIRED pe_images SKIP_RETURN_CODE 77 TIMEOUT 180)
  endforeach()
  if(FORGE_ENABLE_SANITIZERS)
    set_tests_properties(native_console PROPERTIES TIMEOUT 300)
  endif()
  foreach(memory_suite stack image jump indirect)
    add_test(NAME guest_${memory_suite} COMMAND "${Python3_EXECUTABLE}" -B
      "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_${memory_suite}.py" "$<TARGET_FILE:forge>" "${fixtures}/${memory_suite}.exe"
      "${opt}" "${llc}" "$<TARGET_OBJECTS:forge_native_harness>" "$<TARGET_OBJECTS:register_state_harness>" ${harness_linker})
    set_tests_properties(guest_${memory_suite} PROPERTIES FIXTURES_REQUIRED pe_images SKIP_RETURN_CODE 77 TIMEOUT 180)
  endforeach()
  if(FORGE_ENABLE_SANITIZERS)
    # Overlapping the image fault/launch loops with another sanitized suite
    # exceeded its 180-second limit on the two-worker hosted runner.
    set_tests_properties(guest_image PROPERTIES PROCESSORS 2)
  endif()
  set_tests_properties(guest_stack guest_image guest_jump guest_indirect PROPERTIES ENVIRONMENT "FORGE_TEST_LIFT_CONTRACT=$<TARGET_FILE:lift_contract>")
  set_property(TEST guest_jump guest_indirect APPEND PROPERTY ENVIRONMENT "LLVM_DIR=${LLVM_DIR}")
  add_test(NAME guest_checked_memory COMMAND "${Python3_EXECUTABLE}" -B
    "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_checked_memory.py" "$<TARGET_FILE:forge>"
    "${fixtures}/checked-memory.exe" "${opt}" "${llc}" "$<TARGET_OBJECTS:checked_memory_harness>"
    "$<TARGET_FILE:forge_runtime>" ${harness_linker})
  set_tests_properties(guest_checked_memory PROPERTIES FIXTURES_REQUIRED pe_images SKIP_RETURN_CODE 77 TIMEOUT 90)
  add_test(NAME guest_service_abi COMMAND "${Python3_EXECUTABLE}" -B
    "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_service_abi.py" "$<TARGET_FILE:forge>"
    "${fixtures}/service-abi.exe" "${opt}" "${llc}" "$<TARGET_FILE:lift_contract>"
    "$<TARGET_OBJECTS:string_service_harness>" "$<TARGET_OBJECTS:abi_service_harness>"
    "$<TARGET_FILE:forge_runtime>" ${harness_linker})
  set_tests_properties(guest_service_abi PROPERTIES FIXTURES_REQUIRED pe_images SKIP_RETURN_CODE 77 TIMEOUT 120)
  add_test(NAME guest_lstrlen COMMAND "${Python3_EXECUTABLE}" -B
    "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_lstrlen.py" "$<TARGET_FILE:forge>"
    "${fixtures}/lstrlen.exe" "${opt}" "${llc}" "$<TARGET_OBJECTS:string_service_harness>"
    "$<TARGET_FILE:forge_runtime>" "$<TARGET_FILE:lift_contract>" ${harness_linker})
  set_tests_properties(guest_lstrlen PROPERTIES FIXTURES_REQUIRED pe_images SKIP_RETURN_CODE 77 TIMEOUT 90)
  set(process_products "$<TARGET_FILE:forge>" "${fixtures}" "${opt}" "${llc}" "$<TARGET_FILE:lift_contract>"
    "$<TARGET_OBJECTS:process_harness>" "$<TARGET_OBJECTS:abi_service_harness>" "$<TARGET_FILE:forge_runtime>" ${harness_linker})
  set(process_owner "${Python3_EXECUTABLE}" -B "${CMAKE_CURRENT_SOURCE_DIR}/integration/test_process.py")
  if(FORGE_PRESET MATCHES "^(dev|sanitize|release)$")
    # Only grouped tests bind terminal receipts to the exact CTest command.
    set(process_probe "${CMAKE_CURRENT_SOURCE_DIR}/integration/probe_process_interpreter.py")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
      "${process_probe}" "${CMAKE_CURRENT_SOURCE_DIR}/integration/process_execution.py"
      "${CMAKE_CURRENT_SOURCE_DIR}/integration/process_inventory.py")
    execute_process(COMMAND "${Python3_EXECUTABLE}" -B "${process_probe}"
      TIMEOUT 5 RESULT_VARIABLE probe_status OUTPUT_VARIABLE observation ERROR_VARIABLE probe_error)
    if(NOT probe_status STREQUAL "0" OR NOT observation STREQUAL "sys.executable=${Python3_EXECUTABLE}")
      message(FATAL_ERROR
        "Cannot establish exact Python command binding for guest_process.\n"
        "  Python3_EXECUTABLE=${Python3_EXECUTABLE}\n"
        "  Probe status: ${probe_status}\n"
        "  Probe output: ${observation}\n"
        "${probe_error}\n"
        "The selected interpreter must report the same spelling and preserve the -B command. "
        "Reconfigure with a verified Python 3.12 venv using -DPython3_EXECUTABLE=\"/path/to/venv/bin/python\".")
    endif()

    add_test(NAME guest_process COMMAND ${process_owner} --group=process ${process_products})
    set_tests_properties(guest_process PROPERTIES FIXTURES_REQUIRED pe_images RESOURCE_LOCK guest_process
      SKIP_RETURN_CODE 77 TIMEOUT 95)
    if(NOT FORGE_PRESET STREQUAL "release")
      add_test(NAME guest_process_managed COMMAND ${process_owner} --group=managed ${process_products})
      set_tests_properties(guest_process_managed PROPERTIES FIXTURES_REQUIRED pe_images RESOURCE_LOCK guest_process
        SKIP_RETURN_CODE 77 TIMEOUT 65)
    endif()
  else()
    add_test(NAME guest_process COMMAND ${process_owner} ${process_products})
    set_tests_properties(guest_process PROPERTIES FIXTURES_REQUIRED pe_images SKIP_RETURN_CODE 77 TIMEOUT 120)
  endif()
endif()
