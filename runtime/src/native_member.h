#pragma once

#include "forge/native_member_config.h"
#include FORGE_NATIVE_MEMBER_SOURCE_HEADER
#include "forge/native_target.h"
#include "forge/process.h"
#include "native_archive.h"
#include "native_target_observation.h"

#if defined(__clang__)
#define FORGE_MEMBER_COMPILER 1, __clang_major__, __clang_minor__, __clang_patchlevel__
#elif defined(__GNUC__)
#define FORGE_MEMBER_COMPILER 2, __GNUC__, __GNUC_MINOR__, __GNUC_PATCHLEVEL__
#else
#define FORGE_MEMBER_COMPILER 0, 0, 0, 0
#endif
#ifdef __cplusplus
#define FORGE_MEMBER_LANGUAGE __cplusplus
#else
#define FORGE_MEMBER_LANGUAGE 0
#endif
#ifdef __GXX_ABI_VERSION
#define FORGE_MEMBER_CXX_ABI __GXX_ABI_VERSION
#else
#define FORGE_MEMBER_CXX_ABI 0
#endif
#ifdef __EXCEPTIONS
#define FORGE_MEMBER_EXCEPTIONS 1
#else
#define FORGE_MEMBER_EXCEPTIONS 0
#endif
#ifdef __GXX_RTTI
#define FORGE_MEMBER_RTTI 1
#else
#define FORGE_MEMBER_RTTI 0
#endif
#ifdef __OPTIMIZE__
#define FORGE_MEMBER_OPTIMIZED 1
#else
#define FORGE_MEMBER_OPTIMIZED 0
#endif
#ifdef __OPTIMIZE_SIZE__
#define FORGE_MEMBER_OPTIMIZE_SIZE 1
#else
#define FORGE_MEMBER_OPTIMIZE_SIZE 0
#endif
#ifdef __FAST_MATH__
#define FORGE_MEMBER_FAST_MATH 1
#else
#define FORGE_MEMBER_FAST_MATH 0
#endif
#ifdef __has_feature
#define FORGE_MEMBER_HAS_FEATURE(feature) __has_feature(feature)
#else
#define FORGE_MEMBER_HAS_FEATURE(feature) 0
#endif
#if FORGE_MEMBER_HAS_FEATURE(address_sanitizer) || defined(__SANITIZE_ADDRESS__)
#define FORGE_MEMBER_ASAN ForgeSanitizerAddress
#else
#define FORGE_MEMBER_ASAN 0
#endif
#if FORGE_MEMBER_HAS_FEATURE(undefined_behavior_sanitizer)
#define FORGE_MEMBER_UBSAN ForgeSanitizerUndefined
#else
#define FORGE_MEMBER_UBSAN 0
#endif
#if FORGE_MEMBER_HAS_FEATURE(thread_sanitizer) || FORGE_MEMBER_HAS_FEATURE(memory_sanitizer) ||    \
    FORGE_MEMBER_HAS_FEATURE(hwaddress_sanitizer) || FORGE_MEMBER_HAS_FEATURE(cfi)
#define FORGE_MEMBER_UNSUPPORTED_SANITIZER ForgeSanitizerUnsupported
#else
#define FORGE_MEMBER_UNSUPPORTED_SANITIZER 0
#endif
#ifdef __ENVIRONMENT_MAC_OS_X_VERSION_MIN_REQUIRED__
#define FORGE_MEMBER_DEPLOYMENT __ENVIRONMENT_MAC_OS_X_VERSION_MIN_REQUIRED__
#else
#define FORGE_MEMBER_DEPLOYMENT 0
#endif

#ifdef __cplusplus
extern "C" {
#endif
/* Forced into the implementation TU, never supplied by a companion object.
 * Local linkage permits one record per member without changing exported ABI.
 * The supported producer retains these bytes even at optimized configurations. */
__attribute__((used)) static const uint64_t
    ForgeNativeMemberContract[] __asm__("forge_native_member_contract") = {
        FORGE_NATIVE_MEMBER_MAGIC,
        FORGE_NATIVE_MEMBER_VERSION,
        FORGE_NATIVE_MEMBER_ROLE,
        FORGE_NATIVE_MEMBER_PATH,
        FORGE_NATIVE_MEMBER_SOURCE,
        FORGE_NATIVE_MEMBER_HEADERS,
        FORGE_NATIVE_MEMBER_SOURCE_OPTIONS,
        FORGE_NATIVE_MEMBER_PRODUCER,
        FORGE_MEMBER_COMPILER,
        FORGE_MEMBER_LANGUAGE,
        FORGE_MEMBER_CXX_ABI,
        FORGE_MEMBER_EXCEPTIONS,
        FORGE_MEMBER_RTTI,
        FORGE_MEMBER_OPTIMIZED,
        FORGE_MEMBER_OPTIMIZE_SIZE,
        FORGE_MEMBER_FAST_MATH,
        FORGE_MEMBER_ASAN | FORGE_MEMBER_UBSAN | FORGE_MEMBER_UNSUPPORTED_SANITIZER,
        FORGE_MEMBER_DEPLOYMENT,
#include "native_contract_values.def"
};
__attribute__((used)) static const uint64_t ForgeNativeMemberContractSize __asm__(
    "forge_native_member_contract_size") = sizeof(ForgeNativeMemberContract);
#ifdef __cplusplus
}
#endif
