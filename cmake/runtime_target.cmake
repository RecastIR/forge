# Current production archive producer. These options apply to the C++ contract
# observation and all runtime/startup implementation objects alike.
function(forge_runtime_target_options output)
  if(NOT CMAKE_SYSTEM_NAME STREQUAL "Darwin")
    set(${output} "" PARENT_SCOPE)
    return()
  endif()

  if(CMAKE_OSX_ARCHITECTURES)
    if(NOT CMAKE_OSX_ARCHITECTURES STREQUAL "arm64")
      message(FATAL_ERROR "The admitted Forge runtime producer requires one macOS arm64 architecture.")
    endif()
  elseif(NOT CMAKE_SYSTEM_PROCESSOR MATCHES "^(arm64|aarch64)$")
    message(FATAL_ERROR "The admitted Forge runtime producer requires macOS arm64.")
  endif()

  set(flag_variables CMAKE_CXX_FLAGS)
  set(configurations ${CMAKE_CONFIGURATION_TYPES} ${CMAKE_BUILD_TYPE})
  foreach(configuration IN LISTS configurations)
    string(TOUPPER "${configuration}" upper_configuration)
    list(APPEND flag_variables "CMAKE_CXX_FLAGS_${upper_configuration}")
  endforeach()
  list(REMOVE_DUPLICATES flag_variables)

  foreach(variable IN LISTS flag_variables)
    separate_arguments(flags NATIVE_COMMAND "${${variable}}")
    foreach(flag IN LISTS flags)
      if(flag STREQUAL "-mcpu=${FORGE_NATIVE_TARGET_CPU}" OR
         flag STREQUAL "-mbranch-protection=none" OR flag STREQUAL "-msign-return-address=none")
        continue()
      endif()
      if(flag MATCHES "^-m(cpu|arch|tune|attr|abi|branch-protection|sign-return-address|sve-vector-bits)(=|$)" OR
         flag MATCHES "^-target-(cpu|feature|abi)(=|$)" OR
         flag MATCHES "^-Xclang=-target-(cpu|feature|abi)(=|$)")
        message(FATAL_ERROR "${variable} selects unsupported runtime CPU/ABI options (${flag}). "
          "The admitted macOS ARM64 runtime producer uses ${FORGE_NATIVE_TARGET_CPU} with its "
          "default features; deployment, sanitizer and optimization options remain independent.")
      endif()
    endforeach()
  endforeach()

  set(${output} "-mcpu=${FORGE_NATIVE_TARGET_CPU}" PARENT_SCOPE)
endfunction()
