/* Host harness for the CI.4c lifecycle observer (observe.c).
 *
 * observe_fake SCENARIO DIRECTORY [fault=OPERATION]
 *
 * Compiles the unchanged observer for the build host against scripted Win32 functions, so that
 * every classification path, including results Windows cannot be made to produce on demand
 * (WAIT_FAILED, a termination that never completes), runs deterministically in CTest. Files
 * are real files beneath DIRECTORY; time advances only through the waits. After the observer
 * returns, DIRECTORY/handles.txt reports how many handles it left open.
 *
 * This is not a lifecycle observation: it exercises the observer's own decisions. Native
 * behaviour is established only by the research workflow (docs/research/entry-lifecycle-semantics.md).
 */
#define OBSERVE_HOST_FAKE 1
#include "observe.c"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum Kind { KIND_FILE = 1, KIND_EVENT, KIND_PROCESS, KIND_THREAD, KIND_WORKER, KIND_SNAPSHOT };

typedef struct {
    enum Kind kind;
    FILE *file;
    int event;
    int open;
} FakeHandle;

typedef struct {
    const char *name;
    const char *action;
    int threaded;          /* the guest reports a worker and waits at its ready point */
    int initial_retires;   /* the initial thread ends after the ready point */
    int ends;              /* the process ends on its own before the horizon */
    int ends_on_release;   /* the process ends once the release event is set */
    int terminate_ends;    /* TerminateProcess ends the process */
    int phase3_wait_fails; /* WaitForSingleObject on the process fails in phase 3 */
    DWORD initial_exit, worker_exit, process_exit;
} Scenario;

static const Scenario SCENARIOS[] = {
    {"exits", "none", 0, 1, 1, 0, 1, 0, 42, 0, 42},
    {"survives", "none", 1, 1, 0, 0, 1, 0, 2, 0, 0},
    {"release", "release-after-initial", 1, 1, 0, 1, 1, 0, 7, 9, 9},
    {"terminate", "terminate-after-ready", 1, 0, 0, 0, 1, 0, 0, 0, 0},
    {"wait-failed", "none", 1, 1, 0, 0, 1, 1, 2, 0, 0},
    {"cleanup-stuck", "none", 1, 1, 0, 0, 0, 0, 2, 0, 0},
    {"terminate-stuck", "terminate-after-ready", 1, 0, 0, 0, 0, 0, 0, 0, 0},
};

#define FAKE_PID 4100u
#define FAKE_INITIAL 4104u
#define FAKE_WORKER 4108u
#define STILL_ACTIVE 259u
#define MAX_HANDLES 64

static const Scenario *scenario;
static FakeHandle handles[MAX_HANDLES];
static unsigned short command_line[4096];
static DWORD last_error;
static Word clock_ms = 1000;
static int process_ended, initial_ended, worker_ended, ready_signalled;
static DWORD final_process, final_initial, final_worker;
static Handle event_handles[3];

static Handle make(enum Kind kind) {
    for (int i = 1; i < MAX_HANDLES; ++i) {
        if (!handles[i].kind) {
            handles[i].kind = kind;
            handles[i].open = 1;
            return (Handle)(Word)(i * 4);
        }
    }

    abort();
}

static FakeHandle *lookup(Handle handle) {
    Word index = (Word)handle / 4;
    if (index == 0 || index >= MAX_HANDLES || !handles[index].open) {
        abort();
    }

    return &handles[index];
}

static void narrow(const unsigned short *wide, char *out, size_t size) {
    size_t i = 0;
    while (wide[i] && i + 1 < size) {
        out[i] = (char)wide[i];
        ++i;
    }

    out[i] = 0;
}

static void end_process(DWORD status, DWORD initial, DWORD worker) {
    if (process_ended) {
        return;
    }

    process_ended = 1;
    final_process = status;
    if (!initial_ended) {
        initial_ended = 1;
        final_initial = initial;
    }

    if (scenario->threaded && !worker_ended) {
        worker_ended = 1;
        final_worker = worker;
    }
}

unsigned short *GetCommandLineW(void) {
    return command_line;
}

DWORD SetErrorMode(DWORD mode) {
    return mode;
}

Handle CreateFileW(const unsigned short *path, DWORD access, DWORD share, Security *security,
                   DWORD disposition, DWORD flags, Handle tmpl) {
    char name[1024];
    (void)share;
    (void)security;
    (void)flags;
    (void)tmpl;
    narrow(path, name, sizeof(name));
    FILE *file =
        fopen(name, disposition == CREATE_ALWAYS ? "wb" : (access & GENERIC_WRITE ? "ab" : "rb"));
    if (!file) {
        last_error = 3;
        return INVALID_HANDLE;
    }

    Handle handle = make(KIND_FILE);
    lookup(handle)->file = file;
    return handle;
}

int ReadFile(Handle handle, void *buffer, DWORD size, DWORD *read, void *overlapped) {
    (void)overlapped;
    *read = (DWORD)fread(buffer, 1, size, lookup(handle)->file);
    return 1;
}

int WriteFile(Handle handle, const void *buffer, DWORD size, DWORD *written, void *overlapped) {
    (void)overlapped;
    *written = (DWORD)fwrite(buffer, 1, size, lookup(handle)->file);
    return fflush(lookup(handle)->file) == 0;
}

int CloseHandle(Handle handle) {
    FakeHandle *item = lookup(handle);
    int closed = !item->file || fclose(item->file) == 0;
    memset(item, 0, sizeof(*item));
    return closed;
}

Handle CreateEventW(Security *security, int manual, int initial, const unsigned short *name) {
    static int created;
    (void)security;
    (void)manual;
    (void)initial;
    (void)name;
    Handle handle = make(KIND_EVENT);
    lookup(handle)->event = created;
    event_handles[created++ % 3] = handle;
    return handle;
}

int SetEvent(Handle handle) {
    FakeHandle *item = lookup(handle);
    if (item->event == 1 && scenario->ends_on_release) {
        worker_ended = 1;
        final_worker = scenario->worker_exit;
        end_process(scenario->process_exit, scenario->initial_exit, scenario->worker_exit);
    }

    return 1;
}

int CreateProcessW(const unsigned short *application, unsigned short *line, Security *process_attr,
                   Security *thread_attr, int inherit, DWORD flags, void *environment,
                   const unsigned short *directory, StartupInfo *startup, ProcessInfo *info) {
    (void)application;
    (void)line;
    (void)process_attr;
    (void)thread_attr;
    (void)inherit;
    (void)flags;
    (void)environment;
    (void)directory;
    if (scenario->threaded) {
        DWORD row[4] = {TAG_WORKER, FAKE_INITIAL, FAKE_WORKER, 0};
        FILE *guest_records = lookup(startup->error)->file;
        if (fwrite(row, sizeof(row), 1, guest_records) != 1 || fflush(guest_records) != 0) {
            abort();
        }

        ready_signalled = 1;
    }

    info->process = make(KIND_PROCESS);
    info->thread = make(KIND_THREAD);
    info->process_id = FAKE_PID;
    info->thread_id = FAKE_INITIAL;
    return 1;
}

DWORD ResumeThread(Handle thread) {
    (void)lookup(thread);
    return 1;
}

static int signalled(Handle handle) {
    FakeHandle *item = lookup(handle);
    switch (item->kind) {
    case KIND_PROCESS:
        return process_ended;
    case KIND_THREAD:
        return initial_ended;
    case KIND_WORKER:
        return worker_ended;
    case KIND_EVENT:
        return item->event == 0 && ready_signalled;
    default:
        abort();
    }
}

/* The guest's progress between observer waits: it runs to its next scripted point. */
static void advance(void) {
    if (ready_signalled) {
        return;
    }

    if (scenario->initial_retires && !initial_ended) {
        initial_ended = 1;
        final_initial = scenario->initial_exit;
    }

    if (scenario->ends) {
        end_process(scenario->process_exit, scenario->initial_exit, scenario->worker_exit);
    }
}

DWORD WaitForSingleObject(Handle handle, DWORD milliseconds) {
    FakeHandle *item = lookup(handle);
    if (item->kind == KIND_PROCESS && scenario->phase3_wait_fails && milliseconds != 0 &&
        milliseconds != CLEANUP_MS) {
        last_error = 6;
        return WAIT_FAILED;
    }

    advance();
    if (signalled(handle)) {
        clock_ms += 1;
        return WAIT_SIGNALLED;
    }

    clock_ms += milliseconds;
    return WAIT_TIMEOUT;
}

DWORD WaitForMultipleObjects(DWORD count, const Handle *list, int all, DWORD milliseconds) {
    (void)all;
    advance();
    for (DWORD i = 0; i < count; ++i) {
        if (signalled(list[i])) {
            clock_ms += 1;
            if (lookup(list[i])->kind == KIND_EVENT) {
                /* The guest proceeds from its ready point once the observer has seen it. */
                ready_signalled = 0;
                if (scenario->initial_retires) {
                    initial_ended = 1;
                    final_initial = scenario->initial_exit;
                }
            }

            return i;
        }
    }

    clock_ms += milliseconds;
    return WAIT_TIMEOUT;
}

int GetExitCodeThread(Handle handle, DWORD *code) {
    FakeHandle *item = lookup(handle);
    if (item->kind == KIND_THREAD) {
        *code = initial_ended ? final_initial : STILL_ACTIVE;
    } else {
        *code = worker_ended ? final_worker : STILL_ACTIVE;
    }

    return 1;
}

int GetExitCodeProcess(Handle handle, DWORD *code) {
    (void)lookup(handle);
    *code = process_ended ? final_process : STILL_ACTIVE;
    return 1;
}

int TerminateProcess(Handle handle, DWORD status) {
    (void)lookup(handle);
    if (scenario->terminate_ends) {
        end_process(status, status, status);
    }

    return 1;
}

Handle OpenThread(DWORD access, int inherit, DWORD id) {
    (void)access;
    (void)inherit;
    if (id != FAKE_WORKER) {
        last_error = 87;
        return 0;
    }

    return make(KIND_WORKER);
}

Handle CreateToolhelp32Snapshot(DWORD flags, DWORD id) {
    (void)flags;
    (void)id;
    return make(KIND_SNAPSHOT);
}

static int snapshot_position;

int Thread32First(Handle snapshot, ThreadEntry *item) {
    (void)lookup(snapshot);
    snapshot_position = 0;
    return Thread32Next(snapshot, item);
}

int Thread32Next(Handle snapshot, ThreadEntry *item) {
    (void)lookup(snapshot);
    DWORD live[2];
    int count = 0;
    if (!initial_ended) {
        live[count++] = FAKE_INITIAL;
    }

    if (scenario->threaded && !worker_ended) {
        live[count++] = FAKE_WORKER;
    }

    if (snapshot_position >= count) {
        last_error = ERROR_NO_MORE_FILES;
        return 0;
    }

    item->thread_id = live[snapshot_position++];
    item->owner_process_id = FAKE_PID;
    return 1;
}

Word GetTickCount64(void) {
    return clock_ms;
}

DWORD GetLastError(void) {
    return last_error;
}

void SetLastError(DWORD error) {
    last_error = error;
}

static void add_argument(size_t *length, const char *text) {
    if (*length) {
        command_line[(*length)++] = ' ';
    }

    command_line[(*length)++] = '"';
    while (*text && *length < sizeof(command_line) / sizeof(command_line[0]) - 2) {
        command_line[(*length)++] = (unsigned short)*text++;
    }

    command_line[(*length)++] = '"';
}

int main(int argc, char **argv) {
    if (argc < 3 || argc > 4) {
        fprintf(stderr, "usage: observe_fake SCENARIO DIRECTORY [fault=OPERATION]\n");
        return 64;
    }

    for (size_t i = 0; i < sizeof(SCENARIOS) / sizeof(SCENARIOS[0]); ++i) {
        if (strcmp(SCENARIOS[i].name, argv[1]) == 0) {
            scenario = &SCENARIOS[i];
        }
    }

    if (!scenario) {
        fprintf(stderr, "unknown scenario %s\n", argv[1]);
        return 64;
    }

    char path[3][1024];
    const char *names[3] = {"records.bin", "stdout.bin", "observation.txt"};
    for (int i = 0; i < 3; ++i) {
        snprintf(path[i], sizeof(path[i]), "%s/%s", argv[2], names[i]);
    }

    size_t length = 0;
    add_argument(&length, "observe.exe");
    add_argument(&length, "fixture.exe");
    add_argument(&length, path[0]);
    add_argument(&length, path[1]);
    add_argument(&length, "Local\\forge-fake");
    add_argument(&length, scenario->action);
    add_argument(&length, "5000");
    add_argument(&length, path[2]);
    if (argc == 4) {
        add_argument(&length, argv[3]);
    }

    command_line[length] = 0;
    int status = entry();
    int open = 0;
    for (int i = 1; i < MAX_HANDLES; ++i) {
        open += handles[i].open;
    }

    char summary[1024];
    snprintf(summary, sizeof(summary), "%s/handles.txt", argv[2]);
    FILE *file = fopen(summary, "w");
    if (!file || fprintf(file, "open=%d\n", open) < 0 || fclose(file) != 0) {
        return 70;
    }

    return status;
}
