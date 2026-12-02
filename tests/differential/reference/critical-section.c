/* AMD64 SDK oracle. The only other thread tries each live object once, then exits. */
#define WIN32_LEAN_AND_MEAN
#include <stddef.h>
#include <windows.h>

typedef struct {
    ULONGLONG before;
    CRITICAL_SECTION object;
    ULONGLONG after;
} Guarded;

_Static_assert(sizeof(CRITICAL_SECTION) == 40 && __alignof(CRITICAL_SECTION) == 8,
               "AMD64 SDK layout");
_Static_assert(offsetof(Guarded, object) == 8 && offsetof(Guarded, after) == 48,
               "adjacent canaries");

static Guarded objects[2];
static DWORD step;

static void emit(const void *data, DWORD count) {
    DWORD written;
    if (!WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), data, count, &written, NULL) ||
        written != count) {
        ExitProcess(1);
    }
}

static void observe(DWORD operation, DWORD index, DWORD error) {
    DWORD fields[] = {++step, operation, index, error};
    emit(fields, sizeof(fields));
    for (unsigned i = 0; i < 2; ++i) {
        if (objects[i].before != 0x9876543210abcdefULL ||
            objects[i].after != 0xfedcba0123456789ULL) {
            ExitProcess(2);
        }
    }
    emit(&objects[index].object, sizeof(CRITICAL_SECTION));
}

#define MEASURE(op, api, index)                                                                    \
    do {                                                                                           \
        SetLastError(0xdb000001 + step);                                                           \
        api(&objects[index].object);                                                               \
        DWORD error = GetLastError();                                                              \
        observe(op, index, error);                                                                 \
    } while (0)

static DWORD WINAPI tryBoth(void *unused) {
    DWORD acquired = 0;
    (void)unused;
    for (unsigned i = 0; i < 2; ++i) {
        if (TryEnterCriticalSection(&objects[i].object)) {
            acquired |= 1u << i;
            LeaveCriticalSection(&objects[i].object);
        }
    }
    return acquired;
}

static void contender(void) {
    HANDLE thread = CreateThread(NULL, 0, tryBoth, NULL, 0, NULL);
    DWORD acquired;
    if (!thread || WaitForSingleObject(thread, 10000) != WAIT_OBJECT_0 ||
        !GetExitCodeThread(thread, &acquired) || !CloseHandle(thread)) {
        ExitProcess(3);
    }
    observe(5, 0, acquired);
}

void entry(void) {
    for (unsigned i = 0; i < 2; ++i) {
        objects[i].before = 0x9876543210abcdefULL;
        objects[i].after = 0xfedcba0123456789ULL;
        volatile BYTE *opaque = (volatile BYTE *)&objects[i].object;
        for (unsigned j = 0; j < sizeof(CRITICAL_SECTION); ++j) {
            opaque[j] = 0xa5;
        }
    }

    MEASURE(1, InitializeCriticalSection, 0);
    MEASURE(1, InitializeCriticalSection, 1);
    MEASURE(2, EnterCriticalSection, 0);
    MEASURE(2, EnterCriticalSection, 0);
    MEASURE(3, LeaveCriticalSection, 0);
    contender();
    MEASURE(3, LeaveCriticalSection, 0);
    contender();
    MEASURE(4, DeleteCriticalSection, 0);
    MEASURE(1, InitializeCriticalSection, 0);
    MEASURE(2, EnterCriticalSection, 0);
    MEASURE(3, LeaveCriticalSection, 0);
    MEASURE(4, DeleteCriticalSection, 0);
    MEASURE(4, DeleteCriticalSection, 1);
    ExitProcess(42);
}
