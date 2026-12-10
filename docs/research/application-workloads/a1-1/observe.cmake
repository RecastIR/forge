# Explicit developer-only static inspection target. The ordinary build never includes this file.
function(add_a1_observer)
  add_executable(a1_static_observer EXCLUDE_FROM_ALL "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/observe.cpp")
  target_link_libraries(a1_static_observer PRIVATE forge_core)
  target_compile_features(a1_static_observer PRIVATE cxx_std_20)
endfunction()
cmake_language(DEFER CALL add_a1_observer)
