/* AMD64 SDK oracle. Each scenario starts in a fresh explicit-entry process. */
#define WIN32_LEAN_AND_MEAN
#include <stdint.h>
#include <windows.h>

enum { indexLimit = 1088, baseLast = 63, expansionFirst = 64 };

typedef struct {
    DWORD operation;
    DWORD index;
    ULONGLONG result;
    DWORD error;
    DWORD seed;
} Observation;

_Static_assert(sizeof(Observation) == 24 && sizeof(void *) == 8, "AMD64 probe layout");

static const ULONGLONG firstValue = 0xfedcba9876543210ULL;
static const ULONGLONG secondValue = 0x12345678abcdef05ULL;
static const ULONGLONG replacement = 0x8040201008040201ULL;
static Observation rows[indexLimit + 48];
static DWORD count, sharedIndex;

static void record(DWORD op, DWORD index, ULONGLONG result, DWORD error, DWORD seed) {
    if (count == sizeof(rows) / sizeof(rows[0])) {
        ExitProcess(1);
    }

    Observation *row = &rows[count++];
    row->operation = op;
    row->index = index;
    row->result = result;
    row->error = error;
    row->seed = seed;
}

static DWORD allocate(DWORD op) {
    const DWORD seed = 0xdba50000 + op;
    SetLastError(seed);
    const DWORD index = TlsAlloc();
    const DWORD error = GetLastError();
    record(op, TLS_OUT_OF_INDEXES, index, error, seed);
    return index;
}

static void set(DWORD op, DWORD index, ULONGLONG bits) {
    const DWORD seed = 0xdba50000 + op;
    SetLastError(seed);
    const BOOL result = TlsSetValue(index, (void *)(uintptr_t)bits);
    const DWORD error = GetLastError();
    record(op, index, (DWORD)result, error, seed);
}

static void get(DWORD op, DWORD index) {
    const DWORD seed = 0xdba50000 + op;
    SetLastError(seed);
    const void *result = TlsGetValue(index);
    const DWORD error = GetLastError();
    record(op, index, (uintptr_t)result, error, seed);
}

static void release(DWORD op, DWORD index) {
    const DWORD seed = 0xdba50000 + op;
    SetLastError(seed);
    const BOOL result = TlsFree(index);
    const DWORD error = GetLastError();
    record(op, index, (DWORD)result, error, seed);
}

static void lifecycle(void) {
    const DWORD a = allocate(1), b = allocate(2);
    get(3, a);
    get(4, b);
    set(5, a, firstValue);
    set(6, b, secondValue);
    get(7, a);
    get(8, b);
    set(9, a, replacement);
    get(10, a);
    set(11, a, 0);
    get(12, a);
    release(13, b);
    get(14, b);
    set(15, b, secondValue);
    get(16, b);
    release(17, b);
    const DWORD c = allocate(18);
    get(19, c);
    get(20, a);
    release(21, c);
    release(22, a);
}

static void exhaustion(void) {
    for (DWORD i = 0; i <= indexLimit; ++i) {
        if (allocate(31) == TLS_OUT_OF_INDEXES) {
            break;
        }
    }

    get(32, baseLast);
    get(33, expansionFirst);
    set(34, baseLast, firstValue);
    set(35, expansionFirst, secondValue);
    get(36, baseLast);
    get(37, expansionFirst);
    set(38, indexLimit - 1, replacement);
    get(39, indexLimit - 1);
    release(40, expansionFirst);
    get(41, expansionFirst);
    set(42, expansionFirst, secondValue);
    get(43, expansionFirst);
    release(44, expansionFirst);
    const DWORD reused = allocate(45);
    get(46, reused);
    get(47, baseLast);
    get(48, indexLimit - 1);
    allocate(49);
}

static DWORD WINAPI worker(void *unused) {
    (void)unused;
    get(63, sharedIndex);
    set(64, sharedIndex, secondValue);
    get(65, sharedIndex);
    return 57;
}

static void threads(void) {
    sharedIndex = allocate(61);
    set(62, sharedIndex, firstValue);
    HANDLE thread = CreateThread(NULL, 0, worker, NULL, 0, NULL);
    DWORD status;
    if (!thread || WaitForSingleObject(thread, 5000) != WAIT_OBJECT_0 ||
        !GetExitCodeThread(thread, &status) || status != 57 || !CloseHandle(thread)) {
        ExitProcess(2);
    }

    get(66, sharedIndex);
    release(67, sharedIndex);
}

static void validation(void) {
    get(71, expansionFirst);
    get(72, indexLimit - 1);
    set(73, expansionFirst, firstValue);
    get(74, expansionFirst);
    get(75, indexLimit - 1);
    set(76, indexLimit - 1, secondValue);
    get(77, indexLimit - 1);
    get(78, indexLimit);
    set(79, indexLimit, firstValue);
    release(80, indexLimit);
    get(81, TLS_OUT_OF_INDEXES);
    set(82, TLS_OUT_OF_INDEXES, secondValue);
    release(83, TLS_OUT_OF_INDEXES);
    get(84, expansionFirst);
    get(85, indexLimit - 1);
}

void entry(void) {
    const WCHAR *command = GetCommandLineW();
    const WCHAR *end = command;
    while (*end) {
        ++end;
    }

    if (end - command < 2 || end[-2] != L' ') {
        ExitProcess(3);
    }

    switch (end[-1]) {
    case L'l':
        lifecycle();
        break;
    case L'e':
        exhaustion();
        break;
    case L't':
        threads();
        break;
    case L'v':
        validation();
        break;
    default:
        ExitProcess(3);
    }

    DWORD written;
    const DWORD size = count * (DWORD)sizeof(rows[0]);
    if (!WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), rows, size, &written, NULL) ||
        written != size) {
        ExitProcess(4);
    }

    ExitProcess(0x71a2902a);
}
