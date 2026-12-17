# CMAKE_SYSTEM_NAME describes the runtime being built, independently of the machine
# running CMake or the compiler's requested native product. Linux retains its existing
# mechanism analysis/tests only; it is not an admitted generated execution target.
if(CMAKE_SYSTEM_NAME STREQUAL "Darwin" OR CMAKE_SYSTEM_NAME STREQUAL "Linux")
  set(runtime_host_sources
    src/platform/darwin/io.cpp
    src/platform/darwin/output.cpp
    src/platform/darwin/wait.cpp
    src/platform/darwin/host_memory.cpp)
  set(runtime_startup_source src/platform/darwin/startup.cpp)
else()
  message(FATAL_ERROR "No Forge runtime mechanism implementation for ${CMAKE_SYSTEM_NAME}. "
    "macOS ARM64 remains the production target; Windows runtime support is not implemented.")
endif()

include("${PROJECT_SOURCE_DIR}/cmake/runtime_target.cmake")
forge_runtime_target_options(runtime_target_options)

add_library(forge_runtime STATIC
  src/native_contract.cpp
  src/core/runtime.cpp
  src/core/address_space.cpp
  src/core/registration.cpp
  src/core/guest_memory.cpp
  src/core/realization_replay.cpp
  src/core/page_protection.cpp
  src/core/image_query.cpp
  src/compat/win32/critical_section.cpp
  src/compat/win32/dynamic_tls.cpp
  src/compat/win32/virtual_query.cpp
  src/compat/win32/virtual_protect.cpp
  src/core/heap.cpp
  src/compat/process_state.cpp
  src/compat/crt/standard_streams.cpp
  src/compat/crt/format.cpp
  src/compat/crt/fatal.cpp
  src/compat/crt/initterm.cpp
  src/compat/crt/termination.cpp
  src/compat/crt/msvcrt.cpp
  src/compat/crt/math_error.cpp
  src/compat/crt/process_heap.cpp
  src/compat/crt/crt_parameters.cpp
  src/compat/win32/startup_info.cpp
  src/compat/win32/environment.cpp
  src/compat/win32/services.cpp
  src/compat/win32/console.cpp
  src/compat/win32/standard_handles.cpp
  ${runtime_host_sources}
  src/managed_process.cpp
  src/core/process.cpp
  src/compat/win32/process_parameters.cpp)
# The sleep adapter and reservation tests link their own copies of these sources with controlled
# host calls, so each archive member must hold only its own definitions.
set_source_files_properties(src/platform/darwin/wait.cpp src/platform/darwin/host_memory.cpp
  PROPERTIES SKIP_UNITY_BUILD_INCLUSION ON)
target_include_directories(forge_runtime PUBLIC include)
target_include_directories(forge_runtime PRIVATE "${FORGE_NATIVE_GENERATED_INCLUDE}")
target_compile_definitions(forge_runtime PRIVATE
  FORGE_NATIVE_CONTRACT_SYMBOL=forge_runtime_native_contract)
target_compile_options(forge_runtime PRIVATE ${runtime_target_options})
find_package(Threads REQUIRED)
target_link_libraries(forge_runtime PRIVATE Threads::Threads)
target_link_options(forge_runtime INTERFACE ${sanitizer_link_flags})
configure_forge_output(forge_runtime ARCHIVE_OUTPUT_DIRECTORY LIBRARY_OUTPUT_PATH)
configure_forge_cxx(forge_runtime)

# Link this archive only when the translated PE supplies the executable's entry.
add_library(forge_startup STATIC src/startup.cpp ${runtime_startup_source} src/native_contract.cpp)
target_include_directories(forge_startup PRIVATE "${FORGE_NATIVE_GENERATED_INCLUDE}")
target_compile_definitions(forge_startup PRIVATE
  FORGE_NATIVE_CONTRACT_SYMBOL=forge_startup_native_contract)
target_compile_options(forge_startup PRIVATE ${runtime_target_options})
target_link_libraries(forge_startup PUBLIC forge_runtime)
configure_forge_output(forge_startup ARCHIVE_OUTPUT_DIRECTORY LIBRARY_OUTPUT_PATH)
configure_forge_cxx(forge_startup)

include("${PROJECT_SOURCE_DIR}/cmake/native_archive.cmake")
forge_configure_native_archives()
