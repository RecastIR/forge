# Only the opt-in observer links these build-directory copies. Keep the table
# trace and the uninstrumented observer from A2.REC.1 available separately.
include("${CMAKE_CURRENT_LIST_DIR}/../a2-rec1/trace.cmake")

function(observe_once original observed)
  string(FIND "${code}" "${original}" first)
  string(FIND "${code}" "${original}" last REVERSE)
  if(first LESS 0 OR NOT first EQUAL last)
    message(FATAL_ERROR "Review import trace anchor in ${source}")
  endif()
  string(REPLACE "${original}" "${observed}" code "${code}")
  set(code "${code}" PARENT_SCOPE)
endfunction()

function(add_import_trace)
  foreach(unit IN ITEMS guarded_call recovery)
    set(source "${PROJECT_SOURCE_DIR}/compiler/src/lift/${unit}.cpp")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${source}")
    file(READ "${source}" code)
    if(unit STREQUAL "guarded_call")
      set(limit "constexpr size_t maxProofInstructions = 256;")
      set(report [=[
        const auto report = [&](const char *outcome) {
            llvm::outs() << "walk " << call.rva << ' ' << visited.size() << ' '
                         << maxProofInstructions << ' ' << outcome << ' ' << slot.value_or(0) << '\n';
        };]=])
      observe_once("${limit}" "${limit}\n${report}")
      set(stop "!visitPredecessors(decoded, branchPredecessors, rva, false, visitPredecessor)) {")
      observe_once("${stop}" "${stop}
                report(visited.size() > maxProofInstructions ? \"budget\" : \"unproved\");")
      observe_once("return slot;" "report(slot ? \"candidate\" : \"empty\");
        return slot;")
    else()
      observe_once([=[} catch (const InspectionError &) {
                // Only a proven non-returning import]=]
        [=[} catch (const InspectionError &deferred) {
                llvm::outs() << "deferred " << step.rva << ' ' << deferred.what() << '\n';
                // Only a proven non-returning import]=])
    endif()
    set(copy "${CMAKE_CURRENT_BINARY_DIR}/observed_${unit}.cpp")
    file(WRITE "${copy}" "#include \"llvm/Support/raw_ostream.h\"\n${code}")
    list(APPEND sources "${copy}")
  endforeach()
  add_executable(import_trace EXCLUDE_FROM_ALL
    "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/../a2-rec1/trace.cpp" ${sources})
  target_link_libraries(import_trace PRIVATE forge_core)
  configure_forge_cxx(import_trace)
endfunction()
cmake_language(DEFER CALL add_import_trace)
