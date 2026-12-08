# BUILD owns the expected implementation inventory. Generate it from the same
# source lists CMake compiles, independently of any archive later selected by the
# compiler. Runtime-only configurations need neither Python nor LLVM tools.
function(forge_native_digest_words digest output)
  set(words "")
  foreach(index RANGE 0 3)
    math(EXPR offset "${index} * 16")
    string(SUBSTRING "${digest}" ${offset} 16 word)
    list(APPEND words "UINT64_C(0x${word})")
  endforeach()
  string(JOIN ", " result ${words})
  set(${output} "${result}" PARENT_SCOPE)
endfunction()

function(forge_configure_native_archives)
  # A conservative runtime header closure also covers private C++ boundaries.
  # A source edit has its own identity and does not invalidate other source CUs.
  file(GLOB_RECURSE headers CONFIGURE_DEPENDS RELATIVE "${PROJECT_SOURCE_DIR}"
    "${PROJECT_SOURCE_DIR}/runtime/include/*.h"
    "${PROJECT_SOURCE_DIR}/runtime/src/*.h"
    "${PROJECT_SOURCE_DIR}/runtime/src/*.def")
  list(APPEND headers runtime/CMakeLists.txt cmake/native_archive.cmake
    cmake/native_target.cmake cmake/native_target.h.in cmake/runtime_target.cmake
    CMakeLists.txt compiler/targets/darwin-arm64.json)
  list(SORT headers)
  set(header_identity "")
  foreach(header IN LISTS headers)
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
      "${PROJECT_SOURCE_DIR}/${header}")
    file(SHA256 "${PROJECT_SOURCE_DIR}/${header}" digest)
    string(APPEND header_identity "${header}:${digest}\n")
  endforeach()
  string(SHA256 header_digest "${header_identity}")
  forge_native_digest_words("${header_digest}" header_words)

  set(expected "#pragma once\n#include <array>\n#include <cstdint>\n#include <string_view>\n\nnamespace forge::darwin::archive_contract {\nusing Digest = std::array<uint64_t, 4>;\nstruct Member {\n  std::string_view path;\n  Digest identity;\n  Digest source;\n  Digest options;\n};\ninline constexpr Digest Headers = {${header_words}};\n")
  set(processed "")
  foreach(target forge_runtime forge_startup)
    if(target STREQUAL "forge_runtime")
      set(role 0)
      set(role_name Runtime)
    else()
      set(role 1)
      set(role_name Startup)
    endif()
    get_target_property(sources ${target} SOURCES)
    list(LENGTH sources count)
    string(APPEND expected "inline constexpr std::array<Member, ${count}> ${role_name} = {{\n")
    set(manifest "{\n  \"role\": ${role},\n  \"headers\": \"${header_digest}\",\n  \"configuration\": \"${CMAKE_BUILD_TYPE}\",\n  \"configuration_directory\": \"forge/native_archives/${target}\",\n  \"members\": [\n")
    set(separator "")
    foreach(source IN LISTS sources)
      file(REAL_PATH "${source}" absolute BASE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}")
      file(RELATIVE_PATH relative "${PROJECT_SOURCE_DIR}" "${absolute}")
      if(NOT relative MATCHES "^runtime/src/.+\\.cpp$")
        message(FATAL_ERROR "Unexpected source in the native archive inventory: ${source}")
      endif()
      set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${absolute}")
      string(SHA256 identity "${relative}")
      file(SHA256 "${absolute}" source_digest)
      forge_native_digest_words("${identity}" identity_words)
      forge_native_digest_words("${source_digest}" source_words)
      if(NOT relative IN_LIST processed)
        # These are the supported source-specific flags/definitions, before this
        # function adds the record. Actual ABI effects are independently observed
        # in that same CU; this digest identifies the configured recipe only.
        set(source_recipe "")
        foreach(property COMPILE_OPTIONS COMPILE_DEFINITIONS COMPILE_FLAGS INCLUDE_DIRECTORIES)
          get_source_file_property(value "${source}" "${property}")
          string(APPEND source_recipe "${property}=${value}\n")
        endforeach()
        string(SHA256 "source_options_${identity}" "${source_recipe}")
        forge_native_digest_words("${source_options_${identity}}" options_words)
        set(source_header "forge/native_members/${identity}.h")
        file(CONFIGURE OUTPUT "${FORGE_NATIVE_GENERATED_INCLUDE}/${source_header}"
          CONTENT "#pragma once\n#define FORGE_NATIVE_MEMBER_PATH ${identity_words}\n#define FORGE_NATIVE_MEMBER_SOURCE ${source_words}\n#define FORGE_NATIVE_MEMBER_SOURCE_OPTIONS ${options_words}\n" @ONLY)
        set_property(SOURCE "${source}" APPEND PROPERTY COMPILE_DEFINITIONS
          "FORGE_NATIVE_MEMBER_SOURCE_HEADER=\"${source_header}\"")
        list(APPEND processed "${relative}")
      endif()
      forge_native_digest_words("${source_options_${identity}}" options_words)
      string(APPEND expected "  {\"${relative}\", {${identity_words}}, {${source_words}}, {${options_words}}},\n")
      string(APPEND manifest "${separator}    {\"path\": \"${relative}\", \"identity\": \"${identity}\", \"source\": \"${source_digest}\", \"options\": \"${source_options_${identity}}\", \"header\": \"forge/native_members/${identity}.h\"}")
      set(separator ",\n")
    endforeach()
    string(APPEND expected "}};\n")
    string(APPEND manifest "\n  ]\n}\n")
    file(CONFIGURE OUTPUT "${FORGE_NATIVE_GENERATED_INCLUDE}/forge/${target}_inventory.json"
      CONTENT "${manifest}" @ONLY)

    set(recipe "headers=${header_digest}\n")
    foreach(variable CMAKE_CXX_COMPILER CMAKE_CXX_COMPILER_ID CMAKE_CXX_COMPILER_VERSION
        CMAKE_CXX_COMPILER_TARGET CMAKE_CXX_COMPILER_EXTERNAL_TOOLCHAIN CMAKE_CXX_FLAGS
        CMAKE_CXX_STANDARD_LIBRARIES CMAKE_CXX_IMPLICIT_INCLUDE_DIRECTORIES
        CMAKE_CXX_COMPILER_FRONTEND_VARIANT CMAKE_SYSTEM_NAME CMAKE_SYSTEM_PROCESSOR
        CMAKE_SYSROOT CMAKE_OSX_SYSROOT CMAKE_OSX_ARCHITECTURES CMAKE_OSX_DEPLOYMENT_TARGET)
      string(APPEND recipe "${variable}=${${variable}}\n")
    endforeach()
    foreach(property COMPILE_OPTIONS COMPILE_DEFINITIONS INCLUDE_DIRECTORIES
        CXX_STANDARD CXX_EXTENSIONS INTERPROCEDURAL_OPTIMIZATION)
      get_target_property(value ${target} "${property}")
      string(APPEND recipe "target.${property}=${value}\n")
    endforeach()
    foreach(property COMPILE_OPTIONS COMPILE_DEFINITIONS INCLUDE_DIRECTORIES)
      get_directory_property(value "${property}")
      string(APPEND recipe "directory.${property}=${value}\n")
    endforeach()
    set(configurations ${CMAKE_CONFIGURATION_TYPES} "${CMAKE_BUILD_TYPE}")
    if(NOT configurations)
      set(configurations NoConfig)
    endif()
    list(REMOVE_DUPLICATES configurations)
    foreach(configuration IN LISTS configurations)
      if(configuration STREQUAL "NoConfig")
        set(configuration "")
      endif()
      string(TOUPPER "${configuration}" upper)
      get_target_property(ipo ${target} "INTERPROCEDURAL_OPTIMIZATION_${upper}")
      string(SHA256 producer "${recipe}configuration=${configuration}\nflags=${CMAKE_CXX_FLAGS_${upper}}\nipo=${ipo}\n")
      forge_native_digest_words("${producer}" producer_words)
      file(CONFIGURE OUTPUT "${FORGE_NATIVE_GENERATED_INCLUDE}/forge/native_archives/${target}/${configuration}/forge/native_member_config.h"
        CONTENT "#pragma once\n#define FORGE_NATIVE_MEMBER_ROLE UINT64_C(${role})\n#define FORGE_NATIVE_MEMBER_HEADERS ${header_words}\n#define FORGE_NATIVE_MEMBER_PRODUCER ${producer_words}\n" @ONLY)
    endforeach()
    # One implementation CU must remain one inspected archive member. Only these
    # two archives opt out; runtime-only consumers and IPO keep their own settings.
    set_target_properties(${target} PROPERTIES UNITY_BUILD OFF)
    target_include_directories(${target} PRIVATE
      "${FORGE_NATIVE_GENERATED_INCLUDE}/forge/native_archives/${target}/$<CONFIG>")
    target_compile_options(${target} PRIVATE -include "${PROJECT_SOURCE_DIR}/runtime/src/native_member.h")
  endforeach()
  string(APPEND expected "} // namespace forge::darwin::archive_contract\n")
  file(CONFIGURE OUTPUT "${FORGE_NATIVE_GENERATED_INCLUDE}/forge/native_archive_expected.h"
    CONTENT "${expected}" @ONLY)
endfunction()
