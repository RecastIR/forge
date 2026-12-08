/* Windows Server 2022 x64 producer. Link the explicit entry with /nodefaultlib.
 * The only legacy CRT code involved comes from the DLL resolved below. */
#include <math.h>
#include <stddef.h>
#include <windows.h>

_Static_assert(sizeof(struct _exception) == 40 && offsetof(struct _exception, type) == 0 &&
                   offsetof(struct _exception, name) == 8 &&
                   offsetof(struct _exception, arg1) == 16 &&
                   offsetof(struct _exception, arg2) == 24 &&
                   offsetof(struct _exception, retval) == 32,
               "AMD64 CRT math-error record");

int _fltused;
typedef int(__cdecl *Handler)(struct _exception *);
typedef void(__cdecl *Setter)(Handler);
typedef double(__cdecl *Producer)(double);
typedef int *(__cdecl *ErrnoSlot)(void);

static struct {
    DWORD versionMS, versionLS, setterRva, producerRva, errnoRva;
    WCHAR path[MAX_PATH];
} module;

static struct Row {
    DWORD phase, error, crtErrno, setterA, setterB, producerA, producerB, producerErrno;
    int type;
    DWORD reserved;
    double argument, result;
} rows[5];

_Static_assert(sizeof(struct Row) == 56, "capture row");

static volatile unsigned countA, countB;
static volatile double input = -1.0;
static int errorType;
static double errorArgument;

static int __cdecl handlerA(struct _exception *record) {
    ++countA;
    errorType = record->type;
    errorArgument = record->arg1;
    record->retval = 8.0;
    return 1;
}

static int __cdecl handlerB(struct _exception *record) {
    ++countB;
    errorType = record->type;
    errorArgument = record->arg1;
    record->retval = 16.0;
    return 1;
}

static FARPROC resolve(HMODULE dll, const char *name, DWORD *rva) {
    FARPROC address = GetProcAddress(dll, name);
    HMODULE owner;

    if (!address ||
        !GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
                                GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            (LPCSTR)address, &owner) ||
        owner != dll) {
        return NULL;
    }

    *rva = (DWORD)((UINT_PTR)address - (UINT_PTR)dll);
    return address;
}

static BOOL identify(HMODULE dll) {
    DWORD chars = GetModuleFileNameW(dll, module.path, MAX_PATH);

    if (!chars || chars >= MAX_PATH) {
        return FALSE;
    }

    DWORD unused;
    DWORD size = GetFileVersionInfoSizeW(module.path, &unused);

    if (!size) {
        return FALSE;
    }

    HANDLE heap = GetProcessHeap();
    void *buffer = HeapAlloc(heap, 0, size);

    if (!buffer) {
        return FALSE;
    }

    VS_FIXEDFILEINFO *info;
    UINT length;
    BOOL ok = GetFileVersionInfoW(module.path, 0, size, buffer) &&
              VerQueryValueW(buffer, L"\\", (void **)&info, &length) && length >= sizeof(*info) &&
              info->dwSignature == VS_FFI_SIGNATURE;

    if (ok) {
        module.versionMS = info->dwFileVersionMS;
        module.versionLS = info->dwFileVersionLS;
    }

    HeapFree(heap, 0, buffer);
    return ok;
}

static int emit(const void *data, DWORD size) {
    DWORD written;
    return WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), data, size, &written, NULL) &&
           written == size;
}

static int observe(void) {
    HMODULE dll = LoadLibraryExW(L"msvcrt.dll", NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);

    if (!dll || !identify(dll)) {
        return 1;
    }

    Setter setHandler = (Setter)resolve(dll, "__setusermatherr", &module.setterRva);
    Producer domainError = (Producer)resolve(dll, "sqrt", &module.producerRva);
    ErrnoSlot getErrno = (ErrnoSlot)resolve(dll, "_errno", &module.errnoRva);

    if (!setHandler || !domainError || !getErrno || !emit(&module, sizeof(module))) {
        return 2;
    }

    volatile int *slot = getErrno();
    static const Handler handlers[] = {NULL, handlerA, handlerB, NULL, handlerA};

    if (!slot) {
        return 3;
    }

    for (unsigned phase = 0; phase < 5; ++phase) {
        struct Row *row = &rows[phase];

        // Seed both error cells immediately before the setter and snapshot them first.
        errorType = 0;
        errorArgument = 0;
        *slot = 71 + phase;
        SetLastError(0x43210000 + phase);

        if (phase) {
            setHandler(handlers[phase]);
        }

        row->error = GetLastError();
        row->crtErrno = *slot;
        row->setterA = countA;
        row->setterB = countB;

        // The producer runs only after the registration-side snapshot is complete.
        row->result = domainError(input);
        row->producerErrno = *slot;
        row->producerA = countA;
        row->producerB = countB;
        row->type = errorType;
        row->argument = errorArgument;
        row->phase = phase;

        if (!emit(row, sizeof(*row))) {
            return 4;
        }
    }

    return 42;
}

// Returning from a /nodefaultlib entry ends only the main thread, and the loader's idle worker can
// keep the process alive (docs/research/reference-process-reliability.md#findings).
void entry(void) { ExitProcess(observe()); }
