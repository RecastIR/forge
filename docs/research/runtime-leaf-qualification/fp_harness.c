#define _GNU_SOURCE
#include <errno.h>
#include <fenv.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#include <windows.h>
#else
#include <dlfcn.h>
#endif

#if defined(__x86_64__) || defined(_M_X64)
#include <xmmintrin.h>
#endif

#ifdef _MSC_VER
#define NOINLINE __declspec(noinline)
#else
#define NOINLINE __attribute__((noinline))
#endif

#if defined(__clang__)
#pragma STDC FENV_ACCESS ON
#elif defined(_MSC_VER)
#pragma fenv_access(on)
#endif

typedef double (*operation)(double, double);
extern double rtp_musl_fmax(double, double);

/* These controls exercise the identical ABI path without floating arithmetic. */
static NOINLINE double left_identity(double left, double right) {
    (void)right;
    return left;
}

static NOINLINE double right_identity(double left, double right) {
    (void)left;
    return right;
}

/* Deliberately incomplete fmax substitution, isolated to this research harness. */
static NOINLINE double ordinary_max(double left, double right) {
    return left > right ? left : right;
}

static NOINLINE uint64_t invoke(operation volatile selected, uint64_t left_bits,
                                uint64_t right_bits) {
    /* C union representation transfer avoids an intervening libc memcpy call. */
    union representation {
        uint64_t bits;
        double number;
    } left = {left_bits}, right = {right_bits}, result;
    result.number = selected(left.number, right.number);
    return result.bits;
}

static unsigned flags(int value) {
    return ((value & FE_INVALID) ? 1u : 0u) |
           ((value & FE_DIVBYZERO) ? 2u : 0u) |
           ((value & FE_OVERFLOW) ? 4u : 0u) |
           ((value & FE_UNDERFLOW) ? 8u : 0u) |
           ((value & FE_INEXACT) ? 16u : 0u);
}

static uint64_t control(void) {
#if defined(__x86_64__) || defined(_M_X64)
    return _mm_getcsr();
#elif defined(__aarch64__) || defined(__arm64__)
    uint64_t value;
    __asm__ volatile("mrs %0, fpcr" : "=r"(value));
    return value;
#else
    return 0;
#endif
}

static void quoted(const char *text) {
    putchar('"');
    while (*text) {
        unsigned char ch = (unsigned char)*text++;
        if (ch == '\\' || ch == '"') {
            putchar('\\');
            putchar(ch);
        } else if (ch < 32) {
            printf("\\u%04x", ch);
        } else {
            putchar(ch);
        }
    }
    putchar('"');
}

int main(int argc, char **argv) {
    uint64_t patterns[64];
    size_t count = 0;
    operation host = NULL;
    int *runtime_errno = &errno;
    const char *path = NULL;
    uintptr_t offset = 0;
    int legacy_export = -1;
    fenv_t original;
    const int modes[] = {FE_TONEAREST, FE_DOWNWARD, FE_UPWARD, FE_TOWARDZERO};
    const char *mode_names[] = {"nearest", "downward", "upward", "towardzero"};
    const char *variant_names[] = {"runtime", "musl", "ordinary-max-negative",
                                  "left-identity", "right-identity"};

    if (argc != 2 || sizeof(double) != 8 || sizeof(void *) != 8) {
        fprintf(stderr, "usage: fp_harness corpus.txt (binary64, 64-bit only)\n");
        return 2;
    }
    FILE *input = fopen(argv[1], "r");
    if (!input) {
        perror("corpus");
        return 2;
    }
    while (count < 64 && fscanf(input, "%" SCNx64, &patterns[count]) == 1) {
        ++count;
    }
    if (ferror(input) || !feof(input) || count != 20) {
        fprintf(stderr, "expected exactly 20 hexadecimal patterns\n");
        fclose(input);
        return 2;
    }
    fclose(input);

#ifdef _WIN32
    char directory[MAX_PATH], module_path[MAX_PATH], loaded_path[MAX_PATH];
    UINT length = GetSystemDirectoryA(directory, MAX_PATH);
    if (!length || length >= MAX_PATH ||
        snprintf(module_path, MAX_PATH, "%s\\ucrtbase.dll", directory) >= MAX_PATH) {
        return 3;
    }
    HMODULE module = LoadLibraryExA(module_path, NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!module || !GetModuleFileNameA(module, loaded_path, MAX_PATH)) {
        return 3;
    }
    host = (operation)(void *)GetProcAddress(module, "fmax");
    int *(*errno_address)(void) = (int *(*)(void))(void *)GetProcAddress(module, "_errno");
    if (!host || !errno_address) {
        fprintf(stderr, "ucrtbase.dll lacks fmax or _errno\n");
        return 3;
    }
    HMODULE resolved_owner = NULL;
    if (!GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
                               GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                           (LPCSTR)(void *)host, &resolved_owner) || resolved_owner != module) {
        fprintf(stderr, "fmax resolves outside the selected UCRT image\n");
        return 3;
    }
    runtime_errno = errno_address();
    path = loaded_path;
    offset = (uintptr_t)(void *)host - (uintptr_t)module;
    if (snprintf(module_path, MAX_PATH, "%s\\msvcrt.dll", directory) >= MAX_PATH) {
        return 3;
    }
    HMODULE legacy = LoadLibraryExA(module_path, NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!legacy) {
        return 3;
    }
    legacy_export = GetProcAddress(legacy, "fmax") != NULL;
#else
#ifdef __APPLE__
    void *module = dlopen("/usr/lib/libSystem.B.dylib", RTLD_NOW | RTLD_LOCAL);
#else
    void *module = dlopen("libm.so.6", RTLD_NOW | RTLD_LOCAL);
#endif
    if (!module) {
        fprintf(stderr, "%s\n", dlerror());
        return 3;
    }
    void *resolved = dlsym(module, "fmax");
    if (sizeof(host) != sizeof(resolved)) {
        return 3;
    }
    memcpy(&host, &resolved, sizeof(host));
    Dl_info info;
    if (!host || !dladdr((void *)host, &info) || !info.dli_fname) {
        return 3;
    }
    path = info.dli_fname;
    offset = (uintptr_t)(void *)host - (uintptr_t)info.dli_fbase;
#endif

    operation functions[] = {host, rtp_musl_fmax, ordinary_max,
                             left_identity, right_identity};
    printf("{\"kind\":\"identity\",\"runtime_path\":");
    quoted(path);
    printf(",\"export\":\"fmax\",\"symbol_offset\":\"%" PRIxPTR
           "\",\"legacy_msvcrt_fmax_export\":%d,\"errno_same_owner\":%s,"
           "\"patterns\":%zu,\"flags_encoding\":\"invalid=1,divbyzero=2,overflow=4,underflow=8,inexact=16\"}\n",
           offset, legacy_export, runtime_errno == &errno ? "true" : "false", count);

    if (fegetenv(&original) != 0) {
        return 4;
    }
    for (size_t mode = 0; mode < 4; ++mode) {
        for (unsigned seed = 0; seed < 2; ++seed) {
            for (size_t left = 0; left < count; ++left) {
                for (size_t right = 0; right < count; ++right) {
                    for (size_t variant = 0; variant < 5; ++variant) {
                        if (fesetenv(FE_DFL_ENV) || fesetround(modes[mode]) ||
                            feclearexcept(FE_ALL_EXCEPT) ||
                            (seed && feraiseexcept(FE_DIVBYZERO))) {
                            return 4;
                        }
                        unsigned before = flags(fetestexcept(FE_ALL_EXCEPT));
                        int round_before = fegetround();
                        uint64_t control_before = control();
                        errno = 73;
                        *runtime_errno = 73;
#ifdef _WIN32
                        SetLastError(0x76543210);
#endif
                        uint64_t result = invoke(functions[variant], patterns[left], patterns[right]);
#ifdef _WIN32
                        unsigned long last_error = GetLastError();
#else
                        unsigned long last_error = 0;
#endif
                        int runtime_error = *runtime_errno;
                        int harness_error = errno;
                        uint64_t control_after = control();
                        unsigned after = flags(fetestexcept(FE_ALL_EXCEPT));
                        int round_after = fegetround();
                        printf("{\"kind\":\"result\",\"variant\":\"%s\",\"round\":\"%s\","
                               "\"seed\":%u,\"x\":\"%016" PRIx64 "\",\"y\":\"%016" PRIx64
                               "\",\"result\":\"%016" PRIx64 "\",\"flags_before\":%u,\"flags_after\":%u,"
                               "\"round_before\":%d,\"round_after\":%d,\"control_before\":\"%016" PRIx64
                               "\",\"control_after\":\"%016" PRIx64 "\",\"runtime_errno\":%d,"
                               "\"harness_errno\":%d,\"last_error\":%lu}\n",
                               variant_names[variant], mode_names[mode], seed, patterns[left],
                               patterns[right], result, before, after, round_before, round_after,
                               control_before, control_after, runtime_error, harness_error, last_error);
                    }
                }
            }
        }
    }
    if (fesetenv(&original)) {
        return 4;
    }
#ifdef _WIN32
    FreeLibrary(legacy);
    FreeLibrary(module);
#else
    dlclose(module);
#endif
    return ferror(stdout) ? 5 : 0;
}
