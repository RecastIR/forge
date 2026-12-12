# Opt-in diagnostic build. Only the research executable links the instrumented
# translation unit. The unmodified A2.1 command is the admission and timing owner.
include("${CMAKE_CURRENT_LIST_DIR}/../a2-1/observe.cmake")
include("${CMAKE_CURRENT_LIST_DIR}/../a1-1/observe.cmake")

function(add_dispatch_trace)
  set(source "${PROJECT_SOURCE_DIR}/compiler/src/lift/cfg.cpp")
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${source}")
  file(READ "${source}" cfg)
  set(read "auto targets = tables->targets(jump, proof, {begin, end});")
  set(finish "return partition();")
  string(FIND "${cfg}" "${read}" read_position)
  string(FIND "${cfg}" "${finish}" finish_position)
  if(read_position LESS 0 OR finish_position LESS read_position)
    message(FATAL_ERROR "Review CFG probe points")
  endif()
  string(REPLACE "${read}" "${read}
            llvm::outs() << \"table \" << begin << ' ' << site << ' ' << proof.compareRva
                         << ' ' << proof.guardRva << ' ' << proof.loadRva << ' ' << proof.tableRva;
            for (auto dest : targets) {
                llvm::outs() << ' ' << dest;
            }
            llvm::outs() << '\\n';" cfg "${cfg}")
  string(REPLACE "${finish}" "llvm::outs() << \"validated \" << begin << '\\n';
            ${finish}" cfg "${cfg}")
  set(probe "${CMAKE_CURRENT_BINARY_DIR}/observed_cfg.cpp")
  file(WRITE "${probe}" "#include \"llvm/Support/raw_ostream.h\"\n${cfg}")
  add_executable(qr_trace EXCLUDE_FROM_ALL "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/trace.cpp" "${probe}")
  target_link_libraries(qr_trace PRIVATE forge_core)
  configure_forge_cxx(qr_trace)
endfunction()
cmake_language(DEFER CALL add_dispatch_trace)
