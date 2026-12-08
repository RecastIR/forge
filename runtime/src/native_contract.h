#pragma once

#include "forge/native_target.h"
#include "forge/process.h"
#include "native_target_observation.h"

#ifndef FORGE_NATIVE_CONTRACT_SYMBOL
#error "Select a runtime, startup or probe contract symbol for this object."
#endif

#define FORGE_NATIVE_SIZE_NAME_IMPL(symbol) symbol##_size
#define FORGE_NATIVE_SIZE_NAME(symbol) FORGE_NATIVE_SIZE_NAME_IMPL(symbol)

#ifdef __cplusplus
extern "C" {
extern const uint64_t FORGE_NATIVE_CONTRACT_SYMBOL[];
extern const uint64_t FORGE_NATIVE_SIZE_NAME(FORGE_NATIVE_CONTRACT_SYMBOL);
#endif

/* The archive-level observation remains independently compared with target C.
 * native_member.h also emits these expressions in every implementation TU. */
const uint64_t FORGE_NATIVE_CONTRACT_SYMBOL[] = {
#include "native_contract_values.def"
};

const uint64_t
    FORGE_NATIVE_SIZE_NAME(FORGE_NATIVE_CONTRACT_SYMBOL) = sizeof(FORGE_NATIVE_CONTRACT_SYMBOL);
#ifdef __cplusplus
}
#endif

#undef FORGE_NATIVE_SIZE_NAME
#undef FORGE_NATIVE_SIZE_NAME_IMPL
