/* Two observers, one little-endian wire layout. The generated cases contain inputs only. */
#include <stddef.h>
#include <stdint.h>

enum Operation { Decimal, SignedLong, UnsignedLong };

typedef struct {
    enum Operation op;
    int base, store;
    char text[64];
} Input;

static const Input Cases[] = {
#include "integer-inputs.inc"
};

typedef struct {
    uint64_t front;
    char text[64];
    uint64_t left;

    union {
        char *pointer;
        uint64_t bits;
    } end;

    uint64_t right;
} Window;

typedef struct {
    uint32_t index, result;
    int32_t initialError;
    uint32_t initialLast;
    int32_t error;
    uint32_t last;
    Window window;
} Record;

_Static_assert(sizeof(Record) == 120 && sizeof(char *) == 8, "x64 observation layout");

static void prepare(Record *row, uint32_t index) {
    row->index = index;
    row->window.front = UINT64_C(0x123456789abcdef0);
    row->window.left = UINT64_C(0x5a5a5a5a5a5a5a5a);
    row->window.end.bits = UINT64_MAX;
    row->window.right = UINT64_C(0xa5a5a5a5a5a5a5a5);

    for (size_t i = 0; i < sizeof(row->window.text); ++i) {
        row->window.text[i] = Cases[index].text[i];
    }
}

static void relativeEnd(Record *row, uint64_t source) {
    if (row->window.end.bits != UINT64_MAX) {
        row->window.end.bits -= source;
    }
}

#ifdef _WIN32
/* Exact SDK-free imports. No CRT startup, builtins or default libraries. */
_Static_assert(sizeof(int) == 4 && sizeof(long) == 4, "Windows LLP64");
#define IMPORT __declspec(dllimport)
IMPORT int atoi(const char *);
IMPORT long strtol(const char *, char **, int);
IMPORT unsigned long strtoul(const char *, char **, int);
IMPORT int *_errno(void);
IMPORT void SetLastError(uint32_t);
IMPORT uint32_t GetLastError(void);
IMPORT void *GetStdHandle(uint32_t);
IMPORT int WriteFile(void *, const void *, uint32_t, uint32_t *, void *);
IMPORT void ExitProcess(uint32_t);

void entry(void) {
    void *out = GetStdHandle((uint32_t)-11);
    volatile int *cell = _errno();

    for (uint32_t i = 0; i < sizeof(Cases) / sizeof(Cases[0]); ++i) {
        const Input *test = &Cases[i];
        Record row;
        prepare(&row, i);
        char *source = row.window.text;
        char **end = test->store ? &row.window.end.pointer : NULL;
        *cell = 71 + (int)i;
        SetLastError(0x43210000u + i);
        row.initialError = *cell;
        row.initialLast = GetLastError();

        if (test->op == Decimal) {
            row.result = (uint32_t)atoi(source);
        } else if (test->op == SignedLong) {
            row.result = (uint32_t)strtol(source, end, test->base);
        } else {
            row.result = (uint32_t)strtoul(source, end, test->base);
        }

        row.error = *cell;
        row.last = GetLastError();
        relativeEnd(&row, (uintptr_t)source);
        uint32_t written = 0;

        if (!WriteFile(out, &row, sizeof(row), &written, NULL) || written != sizeof(row)) {
            ExitProcess(2);
        }
    }

    ExitProcess(0);
}
#else
#include <forge/msvcrt_process.h>
#include <forge/process.h>
#include <stdio.h>
#include <stdlib.h>

#define WINDOW_VA UINT64_C(0x143211000)

static void require(int ok) {
    if (!ok) {
        abort();
    }
}

static void observe(forge_rt_execution *execution) {
    forge_rt_instance *instance = execution->instance;
    const forge_rt_thread_token thread = execution->thread;
    forge_rt_invocation_token token;
    uint64_t cell;
    require(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
    require(forge_rt_msvcrt_errno(instance, thread, &cell) == FORGE_RT_OK);

    for (uint32_t i = 0; i < sizeof(Cases) / sizeof(Cases[0]); ++i) {
        const Input *test = &Cases[i];
        Record row;
        prepare(&row, i);
        const uint64_t source = WINDOW_VA + offsetof(Window, text);
        const uint64_t end = test->store ? WINDOW_VA + offsetof(Window, end) : 0;
        const int32_t seed = 71 + (int32_t)i;
        forge_rt_memory_fault fault = {31, 32, 33};
        require(forge_rt_write_guest(instance, thread, token, WINDOW_VA, sizeof(Window),
                                     &row.window, sizeof(Window), &fault) == FORGE_RT_OK);
        require(forge_rt_write_guest(instance, thread, token, cell, 4, &seed, 4, &fault) ==
                FORGE_RT_OK);
        require(forge_rt_set_last_error(instance, thread, 0x43210000u + i) == FORGE_RT_OK);
        require(forge_rt_read_guest(instance, thread, token, cell, 4, &row.initialError, 4,
                                    &fault) == FORGE_RT_OK);
        require(forge_rt_get_last_error(instance, thread, &row.initialLast) == FORGE_RT_OK);

        int32_t value;

        if (test->op == Decimal) {
            require(forge_rt_msvcrt_atoi(instance, thread, source, &value, &fault) == FORGE_RT_OK);
            row.result = (uint32_t)value;
        } else if (test->op == SignedLong) {
            require(forge_rt_msvcrt_strtol(instance, thread, source, end, test->base, &value,
                                           &fault) == FORGE_RT_OK);
            row.result = (uint32_t)value;
        } else {
            require(forge_rt_msvcrt_strtoul(instance, thread, source, end, test->base, &row.result,
                                            &fault) == FORGE_RT_OK);
        }

        require(forge_rt_read_guest(instance, thread, token, cell, 4, &row.error, 4, &fault) ==
                FORGE_RT_OK);
        require(forge_rt_get_last_error(instance, thread, &row.last) == FORGE_RT_OK);
        require(forge_rt_read_guest(instance, thread, token, WINDOW_VA, sizeof(Window), &row.window,
                                    sizeof(Window), &fault) == FORGE_RT_OK);
        require(fault.address == 31 && fault.access == 32 && fault.reason == 33);
        relativeEnd(&row, source);
        require(fwrite(&row, sizeof(row), 1, stdout) == 1);
    }

    execution->result.kind = FORGE_RT_RETURNED;
}

int main(void) {
    const forge_rt_backing storage = {sizeof(Window), NULL, NULL, 0};
    const forge_rt_region_template region = {WINDOW_VA, sizeof(Window), 0, 0,
                                             FORGE_RT_READ | FORGE_RT_WRITE};
    const forge_rt_import imports[] = {{"msvcrt.dll", "atoi"},
                                       {"msvcrt.dll", "strtol"},
                                       {"msvcrt.dll", "strtoul"},
                                       {"msvcrt.dll", "_errno"}};
    const forge_rt_artifact artifact = {FORGE_RT_ARTIFACT_VERSION,
                                        WINDOW_VA,
                                        sizeof(Window),
                                        0,
                                        0,
                                        &storage,
                                        1,
                                        &region,
                                        1,
                                        imports,
                                        4,
                                        observe};
    forge_rt_process *process = NULL;
    forge_rt_process_result result;
    require(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
    require(forge_rt_process_register(process, &artifact) == FORGE_RT_OK);
    require(forge_rt_process_run(process, NULL, &result) == FORGE_RT_OK);
    require(result.kind == FORGE_RT_RETURNED && result.status == FORGE_RT_OK && !result.value);
    require(forge_rt_process_destroy(process) == FORGE_RT_OK);
    return fflush(stdout) != 0;
}
#endif
