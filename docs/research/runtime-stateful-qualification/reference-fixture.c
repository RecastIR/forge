/* RTP.2b research fixture. Owns host/Windows storage, never Forge guest memory.
 * Table fields are not inspected. Each case runs in a separate child process. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <corecrt_startup.h>
#include <process.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define LIMIT 512

typedef int (__cdecl *table_fn)(_onexit_table_t *);
typedef int (__cdecl *register_fn)(_onexit_table_t *, _onexit_t);
typedef int *(__cdecl *errno_fn)(void);

_Static_assert(sizeof(FARPROC) == sizeof(uintptr_t),
               "Windows x64 function pointer must fit its recorded address");
_Static_assert(sizeof(FARPROC) == sizeof(LPCWSTR),
               "Windows FROM_ADDRESS must accept the function address representation");

static table_fn initialize_table;
static register_fn register_function;
static table_fn execute_table;
static int *runtime_errno;
static _onexit_table_t first_table = {0}, second_table = {0};
static unsigned call_count, event_count;

static void check_limit(void) {
    if (++event_count > LIMIT) {
        fputs("{\"kind\":\"fixture_limit\"}\n", stdout);
        fflush(stdout);
        ExitProcess(91);
    }
}

static void json_wide(const wchar_t *value) {
    putchar('"');
    for (; *value; ++value) {
        unsigned unit = (unsigned)*value;
        if (unit == '\\' || unit == '"') {
            printf("\\%c", (int)unit);
        } else if (unit < 32 || unit > 126) {
            printf("\\u%04x", unit);
        } else {
            putchar((int)unit);
        }
    }
    putchar('"');
}

static void version_identity(const wchar_t *path) {
    DWORD unused = 0, length = GetFileVersionInfoSizeW(path, &unused);
    if (!length || length > 65536) { fputs("null", stdout); return; }
    void *buffer = malloc(length);
    void *value = NULL;
    UINT fixed_size = 0;
    if (buffer && GetFileVersionInfoW(path, 0, length, buffer) &&
        VerQueryValueW(buffer, L"\\", &value, &fixed_size) &&
        value && fixed_size >= sizeof(VS_FIXEDFILEINFO) &&
        ((VS_FIXEDFILEINFO *)value)->dwSignature == 0xfeef04bd) {
        const VS_FIXEDFILEINFO *fixed = value;
        printf("[%lu,%lu,%lu,%lu]", (unsigned long)(fixed->dwFileVersionMS >> 16),
               (unsigned long)(fixed->dwFileVersionMS & 65535),
               (unsigned long)(fixed->dwFileVersionLS >> 16),
               (unsigned long)(fixed->dwFileVersionLS & 65535));
    } else { fputs("null", stdout); }
    free(buffer);
}

static int module_identity(const char *name, FARPROC address) {
    HMODULE owner = NULL;
    wchar_t path[32768];
    uintptr_t bits = 0;
    LPCWSTR location = NULL;
    memcpy(&bits, &address, sizeof(bits));
    memcpy(&location, &address, sizeof(location));
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
                           GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                           location, &owner)) return 0;
    DWORD length = GetModuleFileNameW(owner, path, (DWORD)(sizeof(path) / sizeof(*path)));
    if (!length || length >= sizeof(path) / sizeof(*path)) return 0;
    printf("{\"kind\":\"function\",\"name\":\"%s\",\"module\":", name);
    json_wide(path);
    printf(",\"rva\":%llu,\"file_version\":", (unsigned long long)(bits - (uintptr_t)owner));
    version_identity(path);
    puts("}");
    return 1;
}

static int resolve(HMODULE module, const char *name, void *destination, size_t size) {
    FARPROC address = GetProcAddress(module, name);
    if (!address || size != sizeof(address) || !module_identity(name, address)) return 0;
    /* Windows x64 GetProcAddress representation; the declared callable signature
     * remains exact. No guest VA or unrelated callback type is converted. */
    memcpy(destination, &address, size);
    return 1;
}

static void before_operation(void) {
    check_limit();
    *runtime_errno = 123;
    SetLastError(0x5a17);
}

static int result(const char *operation, const char *table, int rc) {
    DWORD error = GetLastError();
    int crt_error = *runtime_errno;
    printf("{\"kind\":\"result\",\"operation\":\"%s\",\"table\":\"%s\","
           "\"rc\":%d,\"errno\":%d,\"last_error\":%lu}\n",
           operation, table, rc, crt_error, (unsigned long)error);
    fflush(stdout);
    if (rc != 0) ExitProcess(92);
    return rc;
}

static void initialize(_onexit_table_t *table, const char *name) {
    before_operation();
    result("initialize", name, initialize_table(table));
}

static void add(_onexit_table_t *table, const char *name, _onexit_t callback) {
    before_operation();
    result("register", name, register_function(table, callback));
}

static void execute(_onexit_table_t *table, const char *name) {
    before_operation();
    result("execute", name, execute_table(table));
}

static int called(unsigned id) {
    check_limit();
    ++call_count;
    printf("{\"kind\":\"callback\",\"id\":%u}\n", id);
    fflush(stdout);
    return (int)(100 + id);
}

static int __cdecl callback_one(void) { return called(1); }
static int __cdecl callback_two(void) { return called(2); }
static int __cdecl callback_three(void) { return called(3); }
static int __cdecl callback_register(void) {
    called(4);
    add(&first_table, "A", callback_three);
    return 104;
}
static int __cdecl callback_cross_register(void) {
    called(5);
    add(&second_table, "B", callback_three);
    return 105;
}
static int __cdecl callback_nested_empty(void) {
    called(6);
    execute(&first_table, "A");
    called(7);
    return 106;
}
static int __cdecl callback_nested_registered(void) {
    called(8);
    add(&first_table, "A", callback_three);
    execute(&first_table, "A");
    called(9);
    return 108;
}
static int __cdecl callback_nested_other(void) {
    called(10);
    execute(&second_table, "B");
    called(11);
    return 110;
}
static int __cdecl callback_terminal(void) {
    called(12);
    ExitProcess(37);
}

static void phase(const char *name) {
    printf("{\"kind\":\"phase\",\"name\":\"%s\"}\n", name);
    fflush(stdout);
}

static int run_case(const char *name) {
    initialize(&first_table, "A");
    if (!strcmp(name, "empty")) {
        execute(&first_table, "A");
    } else if (!strcmp(name, "single")) {
        add(&first_table, "A", callback_one);
        execute(&first_table, "A");
    } else if (!strcmp(name, "order")) {
        add(&first_table, "A", callback_one);
        add(&first_table, "A", callback_two);
        add(&first_table, "A", callback_three);
        execute(&first_table, "A");
    } else if (!strcmp(name, "duplicate")) {
        add(&first_table, "A", callback_one);
        add(&first_table, "A", callback_two);
        add(&first_table, "A", callback_one);
        execute(&first_table, "A");
    } else if (!strcmp(name, "growth")) {
        for (unsigned index = 0; index < 130; ++index) {
            add(&first_table, "A", index % 2 ? callback_two : callback_one);
        }
        execute(&first_table, "A");
    } else if (!strcmp(name, "independent") || !strcmp(name, "cross_register") ||
               !strcmp(name, "nested_other")) {
        initialize(&second_table, "B");
        add(&first_table, "A", callback_one);
        add(&second_table, "B", callback_two);
        if (!strcmp(name, "cross_register")) add(&first_table, "A", callback_cross_register);
        if (!strcmp(name, "nested_other")) add(&first_table, "A", callback_nested_other);
        execute(&first_table, "A");
        phase("after_A");
        if (strcmp(name, "nested_other")) execute(&second_table, "B");
    } else if (!strcmp(name, "shared")) {
        _onexit_table_t *other_caller = &first_table;
        add(&first_table, "A", callback_one);
        add(other_caller, "A", callback_two);
        execute(&first_table, "A");
    } else if (!strcmp(name, "reinitialize")) {
        add(&first_table, "A", callback_one);
        execute(&first_table, "A");
        initialize(&first_table, "A");
        add(&first_table, "A", callback_two);
        execute(&first_table, "A");
    } else if (!strcmp(name, "register_during") || !strcmp(name, "nested_same") ||
               !strcmp(name, "nested_registered") || !strcmp(name, "terminal")) {
        add(&first_table, "A", callback_one);
        _onexit_t callback = callback_register;
        if (!strcmp(name, "nested_same")) callback = callback_nested_empty;
        if (!strcmp(name, "nested_registered")) callback = callback_nested_registered;
        if (!strcmp(name, "terminal")) callback = callback_terminal;
        add(&first_table, "A", callback);
        execute(&first_table, "A");
        phase("after_first_execute");
        /* Characterization only: deliberately observes implementation re-use
         * without the documented reinitialize, so a detached new batch is not
         * discarded by a reset. This is never a public-contract guarantee. */
        if (!strcmp(name, "register_during")) execute(&first_table, "A");
    } else {
        return 93;
    }
    printf("{\"kind\":\"complete\",\"callback_count\":%u}\n", call_count);
    return 0;
}

int main(int argc, char **argv) {
    if (argc != 3) return 94;
    const wchar_t *requested;
    if (!strcmp(argv[1], "ucrtbase")) requested = L"ucrtbase.dll";
    else if (!strcmp(argv[1], "api-set")) requested = L"api-ms-win-crt-runtime-l1-1-0.dll";
    else return 95;
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    HMODULE module = LoadLibraryExW(requested, NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!module) {
        printf("{\"kind\":\"unavailable\",\"last_error\":%lu}\n", (unsigned long)GetLastError());
        return 96;
    }
    wchar_t path[32768];
    DWORD length = GetModuleFileNameW(module, path, (DWORD)(sizeof(path) / sizeof(*path)));
    if (!length || length >= sizeof(path) / sizeof(*path)) return 97;
    struct alignment_probe { char prefix; _onexit_table_t table; };
    printf("{\"kind\":\"contract\",\"requested\":\"%s\",\"case\":\"%s\","
           "\"table_bytes\":%llu,\"table_alignment\":%llu,\"loaded_module\":",
           argv[1], argv[2], (unsigned long long)sizeof(_onexit_table_t),
           (unsigned long long)offsetof(struct alignment_probe, table));
    json_wide(path);
    puts("}");
    errno_fn errno_address;
    if (!resolve(module, "_initialize_onexit_table", &initialize_table, sizeof(initialize_table)) ||
        !resolve(module, "_register_onexit_function", &register_function, sizeof(register_function)) ||
        !resolve(module, "_execute_onexit_table", &execute_table, sizeof(execute_table)) ||
        !resolve(module, "_errno", &errno_address, sizeof(errno_address))) return 98;
    runtime_errno = errno_address();
    if (!runtime_errno) return 99;
    fflush(stdout);
    int status = run_case(argv[2]);
    FreeLibrary(module);
    return status;
}
