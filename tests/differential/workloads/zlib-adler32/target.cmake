# An explicit configure-time opt-in, outside ordinary fixture discovery.
function(a1_add_target)
  set(workload "${CMAKE_CURRENT_FUNCTION_LIST_DIR}")
  add_executable(a1_adler32 EXCLUDE_FROM_ALL
    "${workload}/selected.c" "${workload}/reference.c" "${workload}/upstream/adler32.c")
  target_compile_options(a1_adler32 PRIVATE "-ffile-prefix-map=${workload}=a1" "-v")
  # zlib's unselected adler32_combine_ uses signed %= unsigned BASE.
  set_source_files_properties("${workload}/upstream/adler32.c" PROPERTIES
    COMPILE_OPTIONS "-Wno-error=sign-conversion")
  target_link_options(a1_adler32 PRIVATE "-Wl,-Map,a1.map,--cref" "-v")
endfunction()
cmake_language(DEFER CALL a1_add_target)
