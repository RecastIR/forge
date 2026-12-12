# Explicit research target for the Linux core build, following the lift command test.
function(add_qr_observer)
  set(cli "${PROJECT_SOURCE_DIR}/cli/src")
  add_executable(qr_observer EXCLUDE_FROM_ALL
    "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/observe.cpp"
    "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/sites.cpp"
    "${cli}/commands/lift_execution.cpp" "${cli}/analysis_input.cpp"
    "${cli}/diagnostic.cpp" "${cli}/report.cpp" "${cli}/analysis_report.cpp")
  target_include_directories(qr_observer PRIVATE "${cli}")
  target_link_libraries(qr_observer PRIVATE forge_core)
  configure_forge_cxx(qr_observer)
endfunction()
cmake_language(DEFER CALL add_qr_observer)
