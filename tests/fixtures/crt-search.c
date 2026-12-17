/* Valid terminated inputs only. Each observer sees the cases without their expected offsets. */
#include <stddef.h>
#include <stdint.h>

typedef struct {
    int32_t character;
    uint8_t text[32];
} Input;

static const Input Cases[] = {
#include "search-inputs.inc"
};

typedef struct {
    uint64_t front;
    uint8_t text[32];
    uint64_t back;
} Window;

typedef struct {
    uint32_t index;
    int32_t character, initialError;
    uint32_t initialLast;
    int32_t error;
    uint32_t last;
    uint64_t offset;
    Window window;
} Record;

_Static_assert(sizeof(Record) == 80 && sizeof(char *) == 8, "x64 observation layout");

static void prepare(Record *row, uint32_t i) {
    row->index = i;
    row->character = Cases[i].character;
    row->window.front = UINT64_C(0x123456789abcdef0);
    row->window.back = UINT64_C(0x55aa55aa55aa55aa);

    for (size_t j = 0; j < sizeof(row->window.text); ++j) {
        row->window.text[j] = Cases[i].text[j];
    }
}

static uint64_t relative(uint64_t result, uint64_t source) {
    if (!result) {
        return UINT64_MAX;
    }

    /* An unrelated address must never normalize to the null sentinel. */
    const uint64_t delta = result - source;
    return delta < sizeof(Cases[0].text) ? delta : UINT64_MAX - 1;
}

#ifdef _WIN32
#define IMPORT __declspec(dllimport)
IMPORT char *strchr(const char *, int);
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
        Record row;
        prepare(&row, i);
        const char *text = (const char *)row.window.text;
        *cell = 71 + (int32_t)i;
        SetLastError(0x43210000u + i);
        row.initialError = *cell;
        row.initialLast = GetLastError();
        char *result = strchr(text, row.character);
        row.error = *cell;
        row.last = GetLastError();
        row.offset = relative((uintptr_t)result, (uintptr_t)text);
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
        Record row;
        prepare(&row, i);
        const uint64_t source = WINDOW_VA + offsetof(Window, text);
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
        uint64_t result = UINT64_MAX;
        require(forge_rt_msvcrt_strchr(instance, thread, source, row.character, &result, &fault) ==
                FORGE_RT_OK);
        row.offset = relative(result, source);
        require(forge_rt_read_guest(instance, thread, token, cell, 4, &row.error, 4, &fault) ==
                FORGE_RT_OK);
        require(forge_rt_get_last_error(instance, thread, &row.last) == FORGE_RT_OK);
        require(forge_rt_read_guest(instance, thread, token, WINDOW_VA, sizeof(Window), &row.window,
                                    sizeof(Window), &fault) == FORGE_RT_OK);
        require(fault.address == 31 && fault.access == 32 && fault.reason == 33);
        require(fwrite(&row, sizeof(row), 1, stdout) == 1);
    }

    execution->result.kind = FORGE_RT_RETURNED;
    execution->result.value = sizeof(Cases) / sizeof(Cases[0]);
}

int main(void) {
    const forge_rt_backing storage = {sizeof(Window), NULL, NULL, 0};
    const forge_rt_region_template region = {WINDOW_VA, sizeof(Window), 0, 0,
                                             FORGE_RT_READ | FORGE_RT_WRITE};
    const forge_rt_import imports[] = {{"msvcrt.dll", "strchr"}, {"msvcrt.dll", "_errno"}};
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
                                        2,
                                        observe};
    forge_rt_process *process = NULL;
    forge_rt_process_result result;
    require(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
    require(forge_rt_process_register(process, &artifact) == FORGE_RT_OK);
    require(forge_rt_process_run(process, NULL, &result) == FORGE_RT_OK);
    require(result.kind == FORGE_RT_RETURNED && result.status == FORGE_RT_OK &&
            result.value == sizeof(Cases) / sizeof(Cases[0]));
    require(forge_rt_process_destroy(process) == FORGE_RT_OK);
    return fflush(stdout) != 0;
}
#endif
