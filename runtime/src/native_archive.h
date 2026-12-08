#pragma once

#include <stdint.h>

/* Private BUILD-produced member record schema. All words are uint64_t; the
 * native ABI observation follows PrefixWords. This is not a public runtime ABI. */
#define FORGE_NATIVE_MEMBER_MAGIC UINT64_C(0x464f5247454d454d)
#define FORGE_NATIVE_MEMBER_VERSION UINT64_C(1)

enum ForgeNativeMemberWord {
    ForgeMemberMagic,
    ForgeMemberVersion,
    ForgeMemberRole,
    ForgeMemberPath,
    ForgeMemberSource = ForgeMemberPath + 4,
    ForgeMemberHeaders = ForgeMemberSource + 4,
    ForgeMemberSourceOptions = ForgeMemberHeaders + 4,
    ForgeMemberProducer = ForgeMemberSourceOptions + 4,
    ForgeMemberCompiler = ForgeMemberProducer + 4,
    ForgeMemberCompilerMajor,
    ForgeMemberCompilerMinor,
    ForgeMemberCompilerPatch,
    ForgeMemberLanguage,
    ForgeMemberCxxABI,
    ForgeMemberExceptions,
    ForgeMemberRTTI,
    ForgeMemberOptimized,
    ForgeMemberOptimizeSize,
    ForgeMemberFastMath,
    ForgeMemberSanitizers,
    ForgeMemberDeployment,
    ForgeMemberPrefixWords
};

enum ForgeNativeSanitizer {
    ForgeSanitizerAddress = 1,
    ForgeSanitizerUndefined = 2,
    ForgeSanitizerUnsupported = 4
};
