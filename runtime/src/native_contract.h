#pragma once

#include "forge/native_target.h"
#include "forge/process.h"

#ifndef FORGE_NATIVE_CONTRACT_SYMBOL
#error "Select a runtime, startup or probe contract symbol for this object."
#endif

#define FORGE_NATIVE_SIZE_NAME_IMPL(symbol) symbol##_size
#define FORGE_NATIVE_SIZE_NAME(symbol) FORGE_NATIVE_SIZE_NAME_IMPL(symbol)

#ifdef __cplusplus
#define FORGE_NATIVE_ALIGNOF(type) alignof(type)
extern "C" {
extern const uint64_t FORGE_NATIVE_CONTRACT_SYMBOL[];
extern const uint64_t FORGE_NATIVE_SIZE_NAME(FORGE_NATIVE_CONTRACT_SYMBOL);
#else
#define FORGE_NATIVE_ALIGNOF(type) _Alignof(type)
#endif

/* This private, relocation-free observation travels with each native archive.
 * It is compiled by that archive's C++ compiler and flags. The independent
 * target-C probe includes the same expressions against the public definitions. */
#define FORGE_NATIVE_FIELD(type, field)                                                            \
    offsetof(type, field), sizeof(((type *)0)->field),                                             \
        FORGE_NATIVE_ALIGNOF(__typeof__(((type *)0)->field))
#define FORGE_NATIVE_LAYOUT(type, ...) sizeof(type), FORGE_NATIVE_ALIGNOF(type), __VA_ARGS__,

const uint64_t FORGE_NATIVE_CONTRACT_SYMBOL[] = {
    UINT64_C(0x464f524745414249),
    UINT64_C(2),
    FORGE_NATIVE_ABI_DIGEST_WORD0,
    FORGE_NATIVE_ABI_DIGEST_WORD1,
    FORGE_NATIVE_ABI_DIGEST_WORD2,
    FORGE_NATIVE_ABI_DIGEST_WORD3,
    __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__,
    sizeof(void *),
    FORGE_NATIVE_ALIGNOF(void *),
    sizeof(size_t),
    FORGE_NATIVE_ALIGNOF(size_t),
    sizeof(forge_rt_status),
    FORGE_NATIVE_ALIGNOF(forge_rt_status),
    sizeof(forge_rt_thread_token),
    FORGE_NATIVE_ALIGNOF(forge_rt_thread_token),
    sizeof(forge_rt_invocation_token),
    FORGE_NATIVE_ALIGNOF(forge_rt_invocation_token),
    sizeof(forge_rt_process_state),
    FORGE_NATIVE_ALIGNOF(forge_rt_process_state),
    FORGE_RT_ABI_VERSION,
    FORGE_RT_ARTIFACT_VERSION,
    FORGE_RT_NAMED_ARTIFACT_VERSION,
    FORGE_RT_CRT_ARTIFACT_VERSION,
    FORGE_RT_FUNCTION_IMPORT_ARTIFACT_VERSION,
    FORGE_RT_PE_ARTIFACT_VERSION,
    FORGE_RT_PROTECTION_ARTIFACT_VERSION,
    FORGE_RT_QUERY_HEADER_ARTIFACT_VERSION,
    FORGE_RT_LOADER_PAGES_ARTIFACT_VERSION,
#include "native_abi_fields.def"
};

const uint64_t
    FORGE_NATIVE_SIZE_NAME(FORGE_NATIVE_CONTRACT_SYMBOL) = sizeof(FORGE_NATIVE_CONTRACT_SYMBOL);
#ifdef __cplusplus
}
#endif

#undef FORGE_NATIVE_ALIGNOF
#undef FORGE_NATIVE_SIZE_NAME
#undef FORGE_NATIVE_SIZE_NAME_IMPL
#undef FORGE_NATIVE_LAYOUT
#undef FORGE_NATIVE_FIELD
