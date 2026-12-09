#pragma once

/* Observe the implementation compiler, rather than echoing the requested CPU.
 * The admitted profile is generic AArch64, so optional ISA extensions are a
 * mismatch. Compiler-version/capability macros (such as ACLE revision) are not
 * ISA requirements and deliberately do not participate in this comparison. */
#if defined(__aarch64__) && defined(__LP64__)
#define FORGE_OBSERVED_AARCH64 1
#else
#define FORGE_OBSERVED_AARCH64 0
#endif
#if defined(__APPLE__) && defined(__MACH__)
#define FORGE_OBSERVED_APPLE_ABI 1
#else
#define FORGE_OBSERVED_APPLE_ABI 0
#endif
#ifdef __ARM_ARCH
#define FORGE_OBSERVED_ARM_ARCH __ARM_ARCH
#else
#define FORGE_OBSERVED_ARM_ARCH 0
#endif
#ifdef __ARM_PCS_AAPCS64
#define FORGE_OBSERVED_ARM_PCS __ARM_PCS_AAPCS64
#else
#define FORGE_OBSERVED_ARM_PCS 0
#endif
#ifdef __ARM_FP
#define FORGE_OBSERVED_ARM_FP __ARM_FP
#else
#define FORGE_OBSERVED_ARM_FP 0
#endif
#ifdef __ARM_NEON
#define FORGE_OBSERVED_ARM_NEON __ARM_NEON
#else
#define FORGE_OBSERVED_ARM_NEON 0
#endif
#ifdef __ARM_SIZEOF_MINIMAL_ENUM
#define FORGE_OBSERVED_MINIMAL_ENUM __ARM_SIZEOF_MINIMAL_ENUM
#else
#define FORGE_OBSERVED_MINIMAL_ENUM 0
#endif
#ifdef __AARCH64_CMODEL_SMALL__
#define FORGE_OBSERVED_SMALL_CODE_MODEL 1
#else
#define FORGE_OBSERVED_SMALL_CODE_MODEL 0
#endif
#ifdef __PIC__
#define FORGE_OBSERVED_PIC __PIC__
#else
#define FORGE_OBSERVED_PIC 0
#endif
#if defined(__ARM_FEATURE_AES) || defined(__ARM_FEATURE_SHA2) || defined(__ARM_FEATURE_SHA3) ||    \
    defined(__ARM_FEATURE_SHA512) || defined(__ARM_FEATURE_SM3) || defined(__ARM_FEATURE_SM4) ||   \
    defined(__ARM_FEATURE_CRC32) || defined(__ARM_FEATURE_ATOMICS) ||                              \
    defined(__ARM_FEATURE_QRDMX) || defined(__ARM_FEATURE_DOTPROD) ||                              \
    defined(__ARM_FEATURE_FP16_SCALAR_ARITHMETIC) ||                                               \
    defined(__ARM_FEATURE_FP16_VECTOR_ARITHMETIC) || defined(__ARM_FEATURE_FP16_FML) ||            \
    defined(__ARM_FEATURE_COMPLEX) || defined(__ARM_FEATURE_JCVT) ||                               \
    defined(__ARM_FEATURE_FRINT) || defined(__ARM_FEATURE_BF16) ||                                 \
    defined(__ARM_FEATURE_MATMUL_INT8) || defined(__ARM_FEATURE_SVE) ||                            \
    defined(__ARM_FEATURE_SVE2) || defined(__ARM_FEATURE_SME) ||                                   \
    defined(__ARM_FEATURE_MEMORY_TAGGING) || defined(__ARM_FEATURE_RNG) ||                         \
    defined(__ARM_FEATURE_TME) || defined(__ARM_FEATURE_LS64) || defined(__ARM_FEATURE_MOPS) ||    \
    defined(__ARM_FEATURE_RCPC) || defined(__ARM_FEATURE_PAUTH) || defined(__ARM_FEATURE_GCS) ||   \
    defined(__ARM_FEATURE_BTI_DEFAULT) || defined(__ARM_FEATURE_PAC_DEFAULT)
#define FORGE_OBSERVED_OPTIONAL_ISA 1
#else
#define FORGE_OBSERVED_OPTIONAL_ISA 0
#endif

#define FORGE_NATIVE_TARGET_OBSERVATIONS                                                           \
    (__BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__), FORGE_OBSERVED_AARCH64, FORGE_OBSERVED_APPLE_ABI, \
        FORGE_OBSERVED_ARM_ARCH, FORGE_OBSERVED_ARM_PCS, FORGE_OBSERVED_ARM_FP,                    \
        FORGE_OBSERVED_ARM_NEON, FORGE_OBSERVED_MINIMAL_ENUM, FORGE_OBSERVED_SMALL_CODE_MODEL,     \
        FORGE_OBSERVED_PIC, FORGE_OBSERVED_OPTIONAL_ISA, __CHAR_BIT__, ((char)-1 < 0),             \
        sizeof(__WCHAR_TYPE__), ((__WCHAR_TYPE__) - 1 < 0), sizeof(long), sizeof(long double),     \
        FORGE_NATIVE_ALIGNOF(long double), __BIGGEST_ALIGNMENT__
