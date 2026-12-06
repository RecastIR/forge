/* Original RTP.2a reference harness. Native Windows execution, not a Forge provider. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>

#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef int(__cdecl *Compare)(const char *, const char *);
typedef int *(__cdecl *ErrnoAddress)(void);

extern int rtp2a_musl_strcmp(const char *, const char *);

static Compare volatile selected;
static int *legacy_errno;
static HMODULE selected_module;
static Compare system_compare;
static const int errno_sentinel = 173;
static const DWORD error_sentinel = 0x6a09e667;

static int normalized(const char *left, const char *right) {
    int value = rtp2a_musl_strcmp(left, right);
    return (value > 0) - (value < 0);
}

static int staged_negative(const char *left, const char *right) {
    /* Deliberately observe both full strings before comparison. Test-only negative. */
    const volatile unsigned char *a = (const volatile unsigned char *)left;
    const volatile unsigned char *b = (const volatile unsigned char *)right;
    while (*a) {
        ++a;
    }
    while (*b) {
        ++b;
    }
    return normalized(left, right);
}

static int initialize(const char *name) {
    char path[MAX_PATH];
    UINT size = GetSystemDirectoryA(path, MAX_PATH);
    if (!size || size + 12 >= MAX_PATH) {
        return 0;
    }
    memcpy(path + size, "\\msvcrt.dll", 12);
    HMODULE module = LoadLibraryExA(path, NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!module) {
        return 0;
    }
    system_compare = (Compare)(void *)GetProcAddress(module, "strcmp");
    ErrnoAddress get_errno = (ErrnoAddress)(void *)GetProcAddress(module, "_errno");
    if (!system_compare || !get_errno) {
        return 0;
    }
    legacy_errno = get_errno();
    selected_module = module;
    if (!strcmp(name, "msvcrt")) {
        selected = system_compare;
    } else if (!strcmp(name, "musl")) {
        selected = rtp2a_musl_strcmp;
    } else if (!strcmp(name, "normalized")) {
        selected = normalized;
    } else if (!strcmp(name, "staged-negative")) {
        selected = staged_negative;
    } else {
        return 0;
    }
    /* Retain the module for this short process; all buffers die before process exit. */
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    return 1;
}

struct Observation {
    int value;
    int legacy_errno;
    int caller_errno;
    DWORD last_error;
};

static struct Observation observe(const char *left, const char *right) {
    int *caller_errno = &errno;
    *legacy_errno = errno_sentinel;
    *caller_errno = errno_sentinel;
    SetLastError(error_sentinel);
    struct Observation result;
    result.value = selected(left, right);
    result.last_error = GetLastError();
    result.legacy_errno = *legacy_errno;
    result.caller_errno = *caller_errno;
    return result;
}

static int corpus(const char *input_path, const char *output_path) {
    FILE *input = fopen(input_path, "rb");
    FILE *output = fopen(output_path, "wb");
    if (!input || !output) {
        return 3;
    }
    unsigned count = 0, state_changes = 0;
    unsigned legacy_changes = 0, caller_changes = 0, last_error_changes = 0;
    for (;;) {
        uint32_t left_size = 0, right_size = 0;
        char left[2048], right[2048];
        if (fread(&left_size, sizeof(left_size), 1, input) != 1) {
            if (feof(input)) {
                break;
            }
            return 4;
        }
        if (!left_size || left_size > sizeof(left) ||
            fread(left, 1, left_size, input) != left_size ||
            fread(&right_size, sizeof(right_size), 1, input) != 1 ||
            !right_size || right_size > sizeof(right) ||
            fread(right, 1, right_size, input) != right_size ||
            !memchr(left, 0, left_size) || !memchr(right, 0, right_size)) {
            return 5;
        }
        const struct Observation result = observe(left, right);
        state_changes += result.legacy_errno != errno_sentinel ||
                         result.caller_errno != errno_sentinel ||
                         result.last_error != error_sentinel;
        legacy_changes += result.legacy_errno != errno_sentinel;
        caller_changes += result.caller_errno != errno_sentinel;
        last_error_changes += result.last_error != error_sentinel;
        int32_t value = (int32_t)result.value;
        if (fwrite(&value, sizeof(value), 1, output) != 1) {
            return 6;
        }
        ++count;
    }
    if (fclose(input) || fclose(output)) {
        return 7;
    }
    printf("{\"cases\":%u,\"state_changes\":%u,\"legacy_errno_changes\":%u,"
           "\"caller_errno_changes\":%u,\"last_error_changes\":%u}\n",
           count, state_changes, legacy_changes, caller_changes, last_error_changes);
    return 0;
}

static int boundary(unsigned kind, unsigned left_gap, unsigned right_gap) {
    SYSTEM_INFO info;
    GetSystemInfo(&info);
    const size_t page = info.dwPageSize;
    unsigned char *left_map = VirtualAlloc(NULL, page * 3, MEM_RESERVE | MEM_COMMIT,
                                          PAGE_READWRITE);
    unsigned char *right_map = VirtualAlloc(NULL, page * 3, MEM_RESERVE | MEM_COMMIT,
                                           PAGE_READWRITE);
    if (!left_map || !right_map || left_gap > 128 || right_gap > 128) {
        return 8;
    }
    DWORD old = 0;
    if (!VirtualProtect(left_map + page * 2, page, PAGE_NOACCESS, &old) ||
        !VirtualProtect(right_map + page * 2, page, PAGE_NOACCESS, &old)) {
        return 9;
    }
    unsigned char *left = left_map + page * 2 - 65 - left_gap;
    unsigned char *right = right_map + page * 2 - 65 - right_gap;
    memset(left, 'x', 64);
    memset(right, 'x', 64);
    left[64] = right[64] = 0;
    const char *domain = "valid-string";
    if (kind == 1) {
        left[63] = 1;
        right[63] = 255;
    } else if (kind == 2) {
        left = left_map + page - 32;
        right = right_map + page - 17;
        memset(left, 'p', 96);
        memset(right, 'p', 96);
        left[96] = right[96] = 0;
    } else if (kind == 3) {
        right = left;
    } else if (kind == 4) {
        right = left + 1;
    } else if (kind >= 5) {
        domain = "invalid-input-characterization";
        left = left_map + page * 2 - 1;
        right = right_map + page * 2 - 1;
        *left = 'a';
        *right = kind == 5 ? 'z' : 'a';
        if (kind == 7) {
            left = left_map + page * 2;
        } else if (kind == 8) {
            right = right_map + page * 2;
        } else if (kind == 9) {
            left -= 32;
            right -= 32;
            memset(left, 'a', 33);
            memset(right, 'a', 33);
            right[0] = 'z';
        }
    }
    if (!VirtualProtect(left_map, page * 2, PAGE_READONLY, &old) ||
        !VirtualProtect(right_map, page * 2, PAGE_READONLY, &old)) {
        return 10;
    }
    const struct Observation result = observe((const char *)left, (const char *)right);
    printf("{\"kind\":%u,\"domain\":\"%s\",\"page_size\":%zu,"
           "\"left_gap\":%u,\"right_gap\":%u,\"value\":%d,"
           "\"legacy_errno\":%d,\"caller_errno\":%d,\"last_error\":%lu}\n",
           kind, domain, page, left_gap, right_gap, result.value, result.legacy_errno,
           result.caller_errno, (unsigned long)result.last_error);
    if (!VirtualFree(right_map, 0, MEM_RELEASE) || !VirtualFree(left_map, 0, MEM_RELEASE)) {
        return 11;
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 3 || !initialize(argv[1])) {
        return 2;
    }
    if (!strcmp(argv[2], "corpus") && argc == 5) {
        return corpus(argv[3], argv[4]);
    }
    if (!strcmp(argv[2], "identity") && argc == 3) {
        char path[MAX_PATH];
        DWORD size = GetModuleFileNameA(selected_module, path, MAX_PATH);
        if (!size || size >= MAX_PATH) {
            return 12;
        }
        printf("{\"path\":\"");
        for (DWORD i = 0; i < size; ++i) {
            if (path[i] == '\\' || path[i] == '"') {
                putchar('\\');
            }
            putchar(path[i]);
        }
        printf("\",\"strcmp_rva\":%llu}\n",
               (unsigned long long)((uintptr_t)(void *)system_compare -
                                    (uintptr_t)selected_module));
        return 0;
    }
    if (!strcmp(argv[2], "boundary") && argc == 6) {
        return boundary((unsigned)strtoul(argv[3], NULL, 10),
                        (unsigned)strtoul(argv[4], NULL, 10),
                        (unsigned)strtoul(argv[5], NULL, 10));
    }
    return 2;
}
