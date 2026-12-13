# Use the historical walk and table observers unchanged. This additional target
# uses the production recovery callback and has no instrumented translation units.
include("${CMAKE_CURRENT_LIST_DIR}/../a2-rec2b/probe.cmake")

function(add_binding_observer)
  add_executable(binding_observer EXCLUDE_FROM_ALL "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/binding.cpp")
  target_link_libraries(binding_observer PRIVATE forge_core)
  configure_forge_cxx(binding_observer)
endfunction()
cmake_language(DEFER CALL add_binding_observer)
