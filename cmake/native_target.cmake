# One production native profile is consumed by resolution, the independently
# target-compiled ABI probe, and runtime/startup archive compatibility records.
set(native_profile "${PROJECT_SOURCE_DIR}/compiler/targets/darwin-arm64.json")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${native_profile}")
file(READ "${native_profile}" native_profile_json)
string(JSON native_profile_schema GET "${native_profile_json}" schema)
if(NOT native_profile_schema EQUAL 1)
  message(FATAL_ERROR "Unsupported native profile schema: ${native_profile_schema}")
endif()
foreach(field profile triple cpu features deployment abi object_format relocation code_model)
  string(JSON value GET "${native_profile_json}" "${field}")
  string(TOUPPER "${field}" upper_field)
  set("FORGE_NATIVE_TARGET_${upper_field}" "${value}")
endforeach()
if(NOT FORGE_NATIVE_TARGET_ABI STREQUAL "darwin-arm64" OR
   NOT FORGE_NATIVE_TARGET_OBJECT_FORMAT STREQUAL "Mach-O" OR
   NOT FORGE_NATIVE_TARGET_RELOCATION STREQUAL "pic" OR
   NOT FORGE_NATIVE_TARGET_CODE_MODEL STREQUAL "small" OR
   NOT FORGE_NATIVE_TARGET_CPU STREQUAL "generic" OR
   NOT FORGE_NATIVE_TARGET_FEATURES STREQUAL "" OR
   NOT FORGE_NATIVE_TARGET_TRIPLE STREQUAL "arm64-apple-macosx${FORGE_NATIVE_TARGET_DEPLOYMENT}")
  message(FATAL_ERROR "Native profile requires the implemented Darwin ARM64 Mach-O PIC/small contract")
endif()

# A digest is a compatibility identity, not evidence of semantic qualification.
# Bind all declarations and field inventory used by the independent observation.
set(native_abi_inputs
  compiler/targets/darwin-arm64.json
  runtime/include/forge/runtime.h
  runtime/include/forge/process.h
  runtime/include/forge/msvcrt_process.h
  runtime/include/forge/service_signature.h
  runtime/src/native_contract.h
  runtime/src/native_contract_values.def
  runtime/src/native_target_observation.h
  runtime/src/native_abi_fields.def)
set(native_abi_identity "")
foreach(input IN LISTS native_abi_inputs)
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${PROJECT_SOURCE_DIR}/${input}")
  file(SHA256 "${PROJECT_SOURCE_DIR}/${input}" digest)
  string(APPEND native_abi_identity "${input}:${digest}\n")
endforeach()
string(SHA256 FORGE_NATIVE_ABI_DIGEST "${native_abi_identity}")
foreach(index RANGE 0 3)
  math(EXPR offset "${index} * 16")
  string(SUBSTRING "${FORGE_NATIVE_ABI_DIGEST}" ${offset} 16 "FORGE_NATIVE_ABI_DIGEST_WORD${index}")
endforeach()
set(FORGE_NATIVE_GENERATED_INCLUDE "${PROJECT_BINARY_DIR}/generated")
configure_file("${PROJECT_SOURCE_DIR}/cmake/native_target.h.in"
  "${FORGE_NATIVE_GENERATED_INCLUDE}/forge/native_target.h" @ONLY)
