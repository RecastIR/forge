/* SDK-free AMD64 Windows reference only. No CRT startup or linked CRT code. */
#include <stdint.h>

typedef uint32_t Dword;
typedef uint16_t Wide;
typedef uint8_t Byte;
typedef void *Handle;
typedef void (*Proc)(void);

#define IMPORT __declspec(dllimport)
IMPORT Handle LoadLibraryExW(const Wide *, Handle, Dword);
IMPORT Proc GetProcAddress(Handle, const char *);
IMPORT int GetModuleHandleExA(Dword, const char *, Handle *);
IMPORT Dword GetModuleFileNameW(Handle, Wide *, Dword);
IMPORT Dword GetFileVersionInfoSizeW(const Wide *, Dword *);
IMPORT int GetFileVersionInfoW(const Wide *, Dword, Dword, void *);
IMPORT int VerQueryValueW(const void *, const Wide *, void **, Dword *);
IMPORT void *VirtualAlloc(void *, uintptr_t, Dword, Dword);
IMPORT int VirtualProtect(void *, uintptr_t, Dword, Dword *);
IMPORT int VirtualFree(void *, uintptr_t, Dword);
IMPORT Dword GetEnvironmentVariableA(const char *, char *, Dword);
IMPORT Dword SetErrorMode(Dword);
IMPORT void SetLastError(Dword);
IMPORT Dword GetLastError(void);
IMPORT Handle GetStdHandle(Dword);
IMPORT int WriteFile(Handle, const void *, Dword, Dword *, void *);
IMPORT void ExitProcess(Dword);

typedef int (*Compare)(const char *, const char *);
typedef int *(*ErrorSlot)(void);
typedef const char *(*Locale)(int, const char *);
typedef void (*Handler)(const Wide *, const Wide *, const Wide *, unsigned, uintptr_t);
typedef Handler (*Install)(Handler);

enum {
    ReserveCommit = 0x3000,
    Release = 0x8000,
    NoAccess = 1,
    ReadOnly = 2,
    ReadWrite = 4,
    Page = 4096,
    Width = 16,
    LocaleSize = 64,
    CType = 2
};

struct Case {
    Byte left[Width], right[Width], first, second, alias, readonly;
};

#include "corpus.h"

static struct {
    Dword magic, group, versionMS, versionLS, stamp, imageSize;
    Dword compare, errorSlot, locale, install;
    Wide path[260];
    char initial[LocaleSize], active[LocaleSize];
} header;

struct Before {
    Dword index, error;
    int crtError;
    Byte left[Width], right[Width];
};

struct After {
    Dword index, error;
    int crtError, result;
    Dword callbacks;
    Byte left[Width], right[Width];
};

_Static_assert(sizeof(header) == 688 && sizeof(struct Before) == 44 && sizeof(struct After) == 52,
               "reference protocol layout");

static volatile Dword callbacks;
static Handle output;

static void countHandler(const Wide *expression, const Wide *function, const Wide *file,
                         unsigned line, uintptr_t reserved) {
    (void)expression;
    (void)function;
    (void)file;
    (void)line;
    (void)reserved;
    ++callbacks;
}

static int emit(const void *data, Dword size) {
    Dword written;
    return WriteFile(output, data, size, &written, 0) && written == size;
}

static Dword read32(const Byte *bytes) {
    Dword value;
    __builtin_memcpy(&value, bytes, sizeof(value));
    return value;
}

static int identify(Handle dll) {
    Dword length = GetModuleFileNameW(dll, header.path, 260);
    if (!length || length >= 260) {
        return 0;
    }

    /* Read the loaded module's COFF timestamp and PE32+ SizeOfImage. */
    const Byte *base = dll;
    Dword pe = read32(base + 0x3c);
    if (pe > Page - 88 || read32(base + pe) != 0x4550 ||
        (read32(base + pe + 4) & 0xffff) != 0x8664 || (read32(base + pe + 24) & 0xffff) != 0x20b) {
        return 0;
    }

    header.stamp = read32(base + pe + 8);
    header.imageSize = read32(base + pe + 80);
    Dword unused;
    Dword size = GetFileVersionInfoSizeW(header.path, &unused);
    if (!size || size > 1024 * 1024) {
        return 0;
    }

    void *buffer = VirtualAlloc(0, size, ReserveCommit, ReadWrite);
    if (!buffer) {
        return 0;
    }

    void *record;
    int ok = GetFileVersionInfoW(header.path, 0, size, buffer) &&
             VerQueryValueW(buffer, L"\\", &record, &length) && length >= 16;
    if (ok) {
        const Dword *info = record;
        ok = info[0] == 0xfeef04bd;
        header.versionMS = info[2];
        header.versionLS = info[3];
    }

    return VirtualFree(buffer, 0, Release) && ok;
}

static Proc resolve(Handle dll, const char *name, Dword *rva) {
    Proc address = GetProcAddress(dll, name);
    if (!address) {
        if (GetLastError() != 127) {
            ExitProcess(6);
        }
        return 0;
    }

    Handle owner;
    /* FROM_ADDRESS | UNCHANGED_REFCOUNT. Refuse forwarded exports. */
    uintptr_t offset = (uintptr_t)address - (uintptr_t)dll;
    if (!GetModuleHandleExA(6, (const char *)address, &owner) || owner != dll || !offset ||
        offset >= header.imageSize) {
        ExitProcess(7);
    }
    *rva = (Dword)offset;
    return address;
}

static int copyLocale(char *out, const char *value) {
    if (value) {
        for (unsigned i = 0; i < LocaleSize; ++i) {
            out[i] = value[i];
            if (!out[i]) {
                return i != 0;
            }
        }
    }
    return 0;
}

static int protect(Byte *page, Dword access) {
    Dword previous;
    return VirtualProtect(page, Page, access, &previous);
}

static void snapshot(Byte *to, const Byte *from) {
    for (unsigned i = 0; i < Width; ++i) {
        to[i] = from[i];
    }
}

static const char *argument(Byte *window, Byte offset) {
    return offset == 255 ? 0 : (const char *)window + offset;
}

static int observe(Compare compare, volatile int *slot, Byte *pages, unsigned index) {
    const struct Case *test = &corpus[index];
    Byte *left = pages + Page - Width;
    Byte *right = test->alias ? left : left + 2 * Page;
    snapshot(left, test->left);
    snapshot(right, test->right);
    if (test->readonly && (!protect(pages, ReadOnly) || !protect(pages + 2 * Page, ReadOnly))) {
        return 0;
    }

    const char *a = argument(left, test->first);
    const char *b = argument(right, test->second);
    struct Before before;
    before.index = index;
    snapshot(before.left, left);
    snapshot(before.right, right);
    *slot = 71 + (int)(index % 11);
    SetLastError(0x43210000 + index);
    before.error = GetLastError();
    before.crtError = *slot;
    if (!emit(&before, sizeof(before))) {
        return 0;
    }

    /* The pre-call record survives an exception. Undo any effect of writing it. */
    struct After after;
    callbacks = 0;
    *slot = before.crtError;
    SetLastError(before.error);
    after.result = compare(a, b);
    after.error = GetLastError();
    after.crtError = *slot;
    after.callbacks = callbacks;
    after.index = index;
    snapshot(after.left, left);
    snapshot(after.right, right);
    if (!emit(&after, sizeof(after))) {
        return 0;
    }

    return !test->readonly || (protect(pages, ReadWrite) && protect(pages + 2 * Page, ReadWrite));
}

static int run(void) {
    char selector[2];
    if (GetEnvironmentVariableA("FORGE_STRICMP_GROUP", selector, 2) != 1) {
        return 1;
    }

    unsigned group = (unsigned)(selector[0] - 'A');
    if (group >= GROUPS) {
        return 2;
    }

    SetErrorMode(0x8003); /* No critical-error, fault or open-file dialogs. */
    output = GetStdHandle((Dword)-11);
    Handle dll = LoadLibraryExW(L"msvcrt.dll", 0, 0x800); /* SEARCH_SYSTEM32 */
    if (!dll || !identify(dll)) {
        return 3;
    }

    header.magic = 0x31494353;
    header.group = group;
    Compare compare = (Compare)resolve(dll, "_stricmp", &header.compare);
    ErrorSlot errorSlot = (ErrorSlot)resolve(dll, "_errno", &header.errorSlot);
    Locale locale = (Locale)resolve(dll, "setlocale", &header.locale);
    Install install = (Install)resolve(dll, "_set_invalid_parameter_handler", &header.install);
    if (!compare || !errorSlot || !locale || !copyLocale(header.initial, locale(CType, 0))) {
        return 4;
    }

    const char *change = group == 1 ? "C" : group == 2 ? "English_United States.1252" : 0;
    if ((change && !locale(CType, change)) || !copyLocale(header.active, locale(CType, 0)) ||
        !emit(&header, sizeof(header))) {
        return 5;
    }

    if (group >= HANDLER) {
        if (!install) {
            return 8;
        }
        install(countHandler);
        if (install(countHandler) != countHandler) {
            return 12;
        }
    }

    volatile int *slot = errorSlot();
    Byte *pages = VirtualAlloc(0, 4 * Page, ReserveCommit, ReadWrite);
    if (!slot || !pages || !protect(pages + Page, NoAccess) ||
        !protect(pages + 3 * Page, NoAccess)) {
        return 9;
    }

    for (unsigned index = spans[group][0]; index < spans[group][1]; ++index) {
        if (!observe(compare, slot, pages, index)) {
            return 10;
        }
    }

    char final[LocaleSize] = {0};
    if (!copyLocale(final, locale(CType, 0)) || !emit(final, sizeof(final)) ||
        !VirtualFree(pages, 0, Release)) {
        return 11;
    }

    return 42;
}

/* Each job-owned child terminates its entire process, including loader workers. */
void entry(void) { ExitProcess(run()); }
