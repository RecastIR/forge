/* CI.4c lifecycle observer (docs/research/entry-lifecycle-semantics.md).
 *
 * observe.exe FIXTURE RECORDS STDOUT EVENT-PREFIX ACTION HORIZON-MS OBSERVATION [fault=OPERATION]
 *
 * Starts FIXTURE suspended with standard error redirected to RECORDS and standard output to
 * STDOUT, keeps the initial thread's handle from CreateProcessW and observes, independently of
 * the guest's own records:
 *   1. the guest's ready event, or the end of its initial thread or process. A threaded guest
 *      waits at its ready point until the observer has opened its workers and set the proceed
 *      event;
 *   2. the retirement of the initial thread and its exit code, and whether the process is still
 *      running at that moment, with the live thread identities;
 *   3. the end of the process before HORIZON-MS, or its survival through it.
 * ACTION is none, release-after-initial (set the release event once the initial thread retired
 * and the process is still running) or terminate-after-ready (TerminateProcess with 0xE1).
 *
 * OBSERVATION receives one key=value line per fact (forge.entry-lifecycle-observation.v2; the
 * driver entry_lifecycle.py declares every key). Each wait reports its raw result. Only
 * WAIT_TIMEOUT at the horizon yields outcome=survived-horizon; a failed Win32 operation yields
 * outcome=observer-failure and an observer_failure=OPERATION:ERROR fact. Facts produced after
 * the observer terminated a surviving or failed guest carry the cleanup. prefix, so an observer
 * termination status never stands for natural retirement. cleanup_confirmed is reported on
 * every path, and the last line is observer_complete=1.
 *
 * fault=OPERATION makes that one operation fail with INJECTED_ERROR, deterministically, to
 * exercise the failure paths; such an observation never qualifies. The observer ends through
 * the generator's process-exit entry: 0 complete, 2 observer failure, 3 unconfirmed cleanup,
 * 4 the observation could not be published, 64 usage.
 */
typedef unsigned int DWORD;
typedef unsigned long long Word;
typedef void *Handle;
#ifdef OBSERVE_HOST_FAKE
#define IMPORT
#define WINAPI
#else
#define IMPORT __declspec(dllimport)
#define WINAPI __stdcall
#endif

typedef struct {
    DWORD length;
    void *descriptor;
    int inherit;
} Security;

typedef struct {
    DWORD cb;
    unsigned short *reserved, *desktop, *title;
    DWORD x, y, width, height, columns, rows, fill, flags;
    unsigned short show, reserved2;
    unsigned char *reserved3;
    Handle input, output, error;
} StartupInfo;

typedef struct {
    Handle process, thread;
    DWORD process_id, thread_id;
} ProcessInfo;

typedef struct {
    DWORD size, usage, thread_id, owner_process_id;
    int base_priority, delta_priority;
    DWORD flags;
} ThreadEntry;

IMPORT unsigned short *WINAPI GetCommandLineW(void);
IMPORT DWORD WINAPI SetErrorMode(DWORD);
IMPORT Handle WINAPI CreateFileW(const unsigned short *, DWORD, DWORD, Security *, DWORD, DWORD,
                                 Handle);
IMPORT int WINAPI ReadFile(Handle, void *, DWORD, DWORD *, void *);
IMPORT int WINAPI WriteFile(Handle, const void *, DWORD, DWORD *, void *);
IMPORT int WINAPI CloseHandle(Handle);
IMPORT Handle WINAPI CreateEventW(Security *, int, int, const unsigned short *);
IMPORT int WINAPI SetEvent(Handle);
IMPORT int WINAPI CreateProcessW(const unsigned short *, unsigned short *, Security *, Security *,
                                 int, DWORD, void *, const unsigned short *, StartupInfo *,
                                 ProcessInfo *);
IMPORT DWORD WINAPI ResumeThread(Handle);
IMPORT DWORD WINAPI WaitForSingleObject(Handle, DWORD);
IMPORT DWORD WINAPI WaitForMultipleObjects(DWORD, const Handle *, int, DWORD);
IMPORT int WINAPI GetExitCodeThread(Handle, DWORD *);
IMPORT int WINAPI GetExitCodeProcess(Handle, DWORD *);
IMPORT int WINAPI TerminateProcess(Handle, DWORD);
IMPORT Handle WINAPI OpenThread(DWORD, int, DWORD);
IMPORT Handle WINAPI CreateToolhelp32Snapshot(DWORD, DWORD);
IMPORT int WINAPI Thread32First(Handle, ThreadEntry *);
IMPORT int WINAPI Thread32Next(Handle, ThreadEntry *);
IMPORT Word WINAPI GetTickCount64(void);
IMPORT DWORD WINAPI GetLastError(void);
IMPORT void WINAPI SetLastError(DWORD);

#define INVALID_HANDLE ((Handle)(Word) - 1)
#define WAIT_SIGNALLED 0u
#define WAIT_TIMEOUT 258u
#define WAIT_FAILED 0xFFFFFFFFu
#define CREATE_SUSPENDED 0x4u
#define STARTF_USESTDHANDLES 0x100u
#define GENERIC_READ 0x80000000u
#define GENERIC_WRITE 0x40000000u
#define SHARE_ALL 0x7u
#define CREATE_ALWAYS 2u
#define OPEN_EXISTING 3u
#define SYNCHRONIZE 0x00100000u
#define THREAD_QUERY_LIMITED_INFORMATION 0x0800u
#define TH32CS_SNAPTHREAD 0x4u
#define ERROR_NO_MORE_FILES 18u
/* An application-defined error code (bit 29 set), never produced by Windows itself. */
#define INJECTED_ERROR 0x20000F0Fu
/* SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX, inherited by the guest.
 */
#define ERROR_MODE 0x8003u
#define REQUESTED_STATUS 0xE1u
#define CLEANUP_STATUS 0xF1u
#define CLEANUP_MS 10000u
#define MAX_WORKERS 8
#define TAG_MASK 0xFFu
#define TAG_WORKER 3u

#define STATUS_COMPLETE 0
#define STATUS_OBSERVER_FAILURE 2
#define STATUS_UNCONFIRMED 3
#define STATUS_UNPUBLISHED 4
#define STATUS_USAGE 64

enum Action { ACTION_NONE, ACTION_RELEASE, ACTION_TERMINATE, ACTION_INVALID };

/* Static storage keeps every frame below the stack-probe threshold. */
static unsigned short arguments[8][512];
static unsigned short command[1200];
static unsigned short event_name[600];
static char report[8192];
static DWORD report_length;
static unsigned char records[4096];
static Handle workers[MAX_WORKERS];
static DWORD worker_ids[MAX_WORKERS];
static DWORD worker_count;
static int observer_failed;
static const unsigned short *fault;

/* Every handle the observer owns. close_all() releases each exactly once on every exit path. */
static Handle record_file = INVALID_HANDLE;
static Handle output_file = INVALID_HANDLE;
static Handle ready_event;
static Handle release_event;
static Handle proceed_event;
static ProcessInfo process;

static void append(const char *text) {
    while (*text && report_length < sizeof(report) - 1) {
        report[report_length++] = *text++;
    }
}

/* Printable ASCII only, so a fact value can never contain a line break or a separator. */
static void append_wide(const unsigned short *text) {
    while (*text && report_length < sizeof(report) - 1) {
        unsigned short value = *text++;
        report[report_length++] = value > ' ' && value < 0x7F && value != '=' ? (char)value : '?';
    }
}

static void append_number(Word value) {
    char digits[24];
    int count = 0;

    do {
        digits[count++] = (char)('0' + value % 10);
        value /= 10;
    } while (value);

    while (count && report_length < sizeof(report) - 1) {
        report[report_length++] = digits[--count];
    }
}

static void fact(const char *key, Word value) {
    append(key);
    append("=");
    append_number(value);
    append("\n");
}

static void failure(const char *operation, DWORD error) {
    observer_failed = 1;
    append("observer_failure=");
    append(operation);
    append(":");
    append_number(error);
    append("\n");
}

static int equals(const unsigned short *text, const char *literal) {
    while (*literal && *text == (unsigned short)*literal) {
        ++text;
        ++literal;
    }

    return !*literal && !*text;
}

static int starts_with(const unsigned short *text, const char *literal) {
    while (*literal && *text == (unsigned short)*literal) {
        ++text;
        ++literal;
    }

    return !*literal;
}

/* Whether OPERATION is the one named by fault=; if so, it fails with INJECTED_ERROR. */
static int injected(const char *operation) {
    if (!fault || !equals(fault, operation)) {
        return 0;
    }

    SetLastError(INJECTED_ERROR);
    return 1;
}

/* A wait whose raw result is reported as KEY and whose failure is attributed to KEY. */
static DWORD wait_one(const char *key, Handle handle, DWORD milliseconds) {
    DWORD result = injected(key) ? WAIT_FAILED : WaitForSingleObject(handle, milliseconds);

    fact(key, result);
    if (result != WAIT_SIGNALLED && result != WAIT_TIMEOUT) {
        failure(key, GetLastError());
        return WAIT_FAILED;
    }

    return result;
}

static int set_event(const char *operation, Handle event) {
    if (injected(operation) || !SetEvent(event)) {
        failure(operation, GetLastError());
        return 0;
    }

    return 1;
}

static int exit_code_thread(const char *operation, Handle thread, DWORD *code) {
    if (injected(operation) || !GetExitCodeThread(thread, code)) {
        failure(operation, GetLastError());
        return 0;
    }

    return 1;
}

static int exit_code_process(const char *operation, DWORD *code) {
    if (injected(operation) || !GetExitCodeProcess(process.process, code)) {
        failure(operation, GetLastError());
        return 0;
    }

    return 1;
}

static int terminate(const char *operation, DWORD status) {
    if (injected(operation) || !TerminateProcess(process.process, status)) {
        failure(operation, GetLastError());
        return 0;
    }

    return 1;
}

/* Split the command line into arguments, honouring double quotes without escapes. */
static int parse_arguments(void) {
    const unsigned short *cursor = GetCommandLineW();
    int count = -1;

    while (*cursor) {
        while (*cursor == ' ' || *cursor == '\t') {
            ++cursor;
        }

        if (!*cursor) {
            break;
        }

        unsigned short *out = count >= 0 && count < 8 ? arguments[count] : 0;
        unsigned int length = 0;
        int quoted = 0;
        while (*cursor && (quoted || (*cursor != ' ' && *cursor != '\t'))) {
            if (*cursor == '"') {
                quoted = !quoted;
            } else if (out && length < 511) {
                out[length++] = *cursor;
            }

            ++cursor;
        }

        if (out) {
            out[length] = 0;
        }

        ++count;
    }

    return count;
}

/* A decimal horizon of one to nine digits, so that it fits a DWORD wait; 0 when invalid. */
static Word parse_horizon(const unsigned short *text) {
    Word value = 0;
    int digits = 0;

    while (*text >= '0' && *text <= '9' && digits < 10) {
        value = value * 10 + (Word)(*text++ - '0');
        ++digits;
    }

    return *text || digits == 0 || digits > 9 ? 0 : value;
}

static enum Action parse_action(const unsigned short *text) {
    return equals(text, "none")                    ? ACTION_NONE
           : equals(text, "release-after-initial") ? ACTION_RELEASE
           : equals(text, "terminate-after-ready") ? ACTION_TERMINATE
                                                   : ACTION_INVALID;
}

static unsigned int copy(unsigned short *out, unsigned int at, const unsigned short *text) {
    while (*text) {
        out[at++] = *text++;
    }

    out[at] = 0;
    return at;
}

static Handle create_event(const char *suffix) {
    unsigned int length = copy(event_name, 0, arguments[3]);

    while (*suffix) {
        event_name[length++] = (unsigned short)*suffix++;
    }

    event_name[length] = 0;
    return injected("create-event") ? 0 : CreateEventW(0, 1, 0, event_name);
}

static Handle create_output(const char *operation, const unsigned short *path) {
    Security inherit = {sizeof(Security), 0, 1};

    if (injected(operation)) {
        return INVALID_HANDLE;
    }

    return CreateFileW(path, GENERIC_WRITE, SHARE_ALL, &inherit, CREATE_ALWAYS, 0, 0);
}

static DWORD remaining(Word deadline) {
    Word now = GetTickCount64();
    return now >= deadline ? 0u : (DWORD)(deadline - now);
}

static void close_handle(Handle *handle) {
    if (*handle && *handle != INVALID_HANDLE) {
        CloseHandle(*handle);
    }

    *handle = 0;
}

static void close_all(void) {
    for (DWORD i = 0; i < worker_count; ++i) {
        close_handle(&workers[i]);
    }

    close_handle(&record_file);
    close_handle(&output_file);
    close_handle(&ready_event);
    close_handle(&release_event);
    close_handle(&proceed_event);
    close_handle(&process.thread);
    close_handle(&process.process);
}

/* Report PREFIX_ids, PREFIX_count and PREFIX_initial_live for the guest's live threads. */
static void live_threads(const char *prefix) {
    Handle snapshot = injected("snapshot") ? INVALID_HANDLE
                                           : CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
    ThreadEntry entry = {sizeof(ThreadEntry), 0, 0, 0, 0, 0, 0};
    Word count = 0;
    int initial_live = 0;

    if (snapshot == INVALID_HANDLE) {
        failure("snapshot", GetLastError());
        return;
    }

    append(prefix);
    append("_ids=");
    int more = Thread32First(snapshot, &entry);
    while (more) {
        if (entry.owner_process_id == process.process_id) {
            append(count ? "," : "");
            append_number(entry.thread_id);
            initial_live |= entry.thread_id == process.thread_id;
            ++count;
        }

        more = Thread32Next(snapshot, &entry);
    }

    append("\n");
    DWORD error = GetLastError();
    CloseHandle(snapshot);
    if (error != ERROR_NO_MORE_FILES) {
        failure("snapshot-walk", error);
        return;
    }

    append(prefix);
    append("_count=");
    append_number(count);
    append("\n");
    append(prefix);
    append("_initial_live=");
    append_number((Word)initial_live);
    append("\n");
}

/* Open every worker that the guest has reported so far in its record file. */
static void open_workers(void) {
    Handle file = injected("open-records")
                      ? INVALID_HANDLE
                      : CreateFileW(arguments[1], GENERIC_READ, SHARE_ALL, 0, OPEN_EXISTING, 0, 0);
    DWORD size = 0;

    if (file == INVALID_HANDLE) {
        failure("open-records", GetLastError());
        return;
    }

    if (injected("read-records") || !ReadFile(file, records, sizeof(records), &size, 0)) {
        failure("read-records", GetLastError());
        size = 0;
    }

    CloseHandle(file);
    for (DWORD offset = 0; offset + 16 <= size; offset += 16) {
        const DWORD *row = (const DWORD *)(records + offset);
        if ((row[0] & TAG_MASK) != TAG_WORKER) {
            continue;
        }

        if (worker_count == MAX_WORKERS) {
            failure("too-many-workers", MAX_WORKERS);
            return;
        }

        worker_ids[worker_count] = row[2];
        workers[worker_count] =
            injected("open-worker")
                ? 0
                : OpenThread(SYNCHRONIZE | THREAD_QUERY_LIMITED_INFORMATION, 0, row[2]);
        if (!workers[worker_count]) {
            failure("open-worker", GetLastError());
        }

        ++worker_count;
    }

    fact("workers_opened", worker_count);
}

/* Final thread exit codes, read once the process is known to have ended. PREFIX is "" for a
 * process that ended on its own or through the requested action, and "cleanup." after the
 * observer terminated it. */
static void final_thread_exits(const char *prefix) {
    DWORD code = 0;

    if (exit_code_thread("final-exit-code", process.thread, &code)) {
        append(prefix);
        fact("initial_final_exit", code);
    }

    for (DWORD i = 0; i < worker_count; ++i) {
        if (workers[i] && exit_code_thread("worker-exit-code", workers[i], &code)) {
            append(prefix);
            append("worker_exit.");
            append_number(worker_ids[i]);
            append("=");
            append_number(code);
            append("\n");
        }
    }
}

/* Write the observation; a full report buffer or a failed write is STATUS_UNPUBLISHED. */
static int publish(int status) {
    fact("observer_status", (Word)status);
    append("observer_complete=1\n");
    if (report_length == sizeof(report) - 1) {
        return STATUS_UNPUBLISHED;
    }

    Handle file = create_output("publish", arguments[6]);
    DWORD written = 0;

    if (file == INVALID_HANDLE) {
        return STATUS_UNPUBLISHED;
    }

    int complete = WriteFile(file, report, report_length, &written, 0) && written == report_length;
    complete = CloseHandle(file) && complete;
    return complete ? status : STATUS_UNPUBLISHED;
}

/* Stop a guest that has not been confirmed to end, and confirm that it did. */
static int clean_up(int ended) {
    if (!process.process) {
        fact("process_created", 0);
        fact("cleanup_confirmed", 1);
        return 1;
    }

    fact("cleanup.required", (Word)!ended);
    if (ended) {
        final_thread_exits("");
        fact("cleanup_confirmed", 1);
        return 1;
    }

    fact("cleanup.terminate", (Word)terminate("cleanup-terminate", CLEANUP_STATUS));
    int confirmed = wait_one("cleanup.wait", process.process, CLEANUP_MS) == WAIT_SIGNALLED;
    if (confirmed) {
        DWORD code = 0;
        if (exit_code_process("cleanup-exit-code", &code)) {
            fact("cleanup.process_exit", code);
        }

        final_thread_exits("cleanup.");
    }

    fact("cleanup_confirmed", (Word)confirmed);
    return confirmed;
}

/* Record OUTCOME, clean up, release every handle and publish. ENDED means the guest process is
 * known to have ended before cleanup. */
static int finish(const char *outcome, int ended) {
    append("outcome=");
    append(observer_failed ? "observer-failure" : outcome);
    append("\n");
    int confirmed = clean_up(ended);
    close_all();
    int status = !confirmed       ? STATUS_UNCONFIRMED
                 : observer_failed ? STATUS_OBSERVER_FAILURE
                                   : STATUS_COMPLETE;
    return publish(status);
}

static int usage(void) {
    append("observer_failure=usage:0\n");
    int published = publish(STATUS_USAGE);
    return published == STATUS_UNPUBLISHED ? STATUS_UNPUBLISHED : STATUS_USAGE;
}

int entry(void) {
    int count = parse_arguments();
    if (count < 7 || count > 8 || (count == 8 && !starts_with(arguments[7], "fault="))) {
        return usage();
    }

    if (count == 8) {
        fault = arguments[7] + 6;
    }

    enum Action action = parse_action(arguments[4]);
    Word horizon = parse_horizon(arguments[5]);
    if (action == ACTION_INVALID || horizon == 0 || (fault && !*fault)) {
        return usage();
    }

    fact("schema_version", 2);
    append("fault=");
    if (fault) {
        append_wide(fault);
    } else {
        append("none");
    }

    append("\naction=");
    append_wide(arguments[4]);
    append("\n");
    fact("horizon_ms", horizon);
    fact("error_mode", ERROR_MODE);
    SetErrorMode(ERROR_MODE);

    /* Setup: inheritable outputs, the three events and the suspended guest. */
    record_file = create_output("create-records", arguments[1]);
    if (record_file == INVALID_HANDLE) {
        failure("create-records", GetLastError());
        return finish("observer-failure", 0);
    }

    output_file = create_output("create-stdout", arguments[2]);
    if (output_file == INVALID_HANDLE) {
        failure("create-stdout", GetLastError());
        return finish("observer-failure", 0);
    }

    ready_event = create_event("-ready");
    release_event = ready_event ? create_event("-release") : 0;
    proceed_event = release_event ? create_event("-proceed") : 0;
    if (!proceed_event) {
        failure("create-event", GetLastError());
        return finish("observer-failure", 0);
    }

    unsigned int length = 0;
    command[length++] = '"';
    length = copy(command, length, arguments[0]);
    command[length++] = '"';
    command[length++] = ' ';
    copy(command, length, arguments[3]);

    StartupInfo startup = {0};
    startup.cb = sizeof(StartupInfo);
    startup.flags = STARTF_USESTDHANDLES;
    startup.output = output_file;
    startup.error = record_file;
    if (injected("create-process") ||
        !CreateProcessW(0, command, 0, 0, 1, CREATE_SUSPENDED, 0, 0, &startup, &process)) {
        failure("create-process", GetLastError());
        process.process = 0;
        process.thread = 0;
        return finish("observer-failure", 0);
    }

    fact("process_created", 1);
    close_handle(&record_file);
    close_handle(&output_file);
    fact("initial_thread_id", process.thread_id);
    Word start = GetTickCount64();
    Word deadline = start + horizon;
    if (injected("resume") || ResumeThread(process.thread) == (DWORD)-1) {
        failure("resume", GetLastError());
        return finish("observer-failure", 0);
    }

    /* Phase 1: the guest's ready point, or an earlier end of its initial thread or process. */
    Handle first[3] = {ready_event, process.thread, process.process};
    DWORD woke = injected("phase1_wait") ? WAIT_FAILED
                                         : WaitForMultipleObjects(3, first, 0, remaining(deadline));
    fact("phase1_wait", woke);
    if (woke > 2u && woke != WAIT_TIMEOUT) {
        failure("phase1_wait", GetLastError());
        return finish("observer-failure", 0);
    }

    fact("ready", woke == 0);
    int requested = 0;
    if (woke == 0) {
        open_workers();
        if (action == ACTION_TERMINATE) {
            requested = terminate("terminate-request", REQUESTED_STATUS);
            fact("terminate_requested", (Word)requested);
        } else {
            set_event("set-proceed", proceed_event);
        }
    }

    if (observer_failed) {
        return finish("observer-failure", 0);
    }

    /* Phase 2: retirement of the initial thread, observed through its own handle. */
    int initial_retired = 0;
    if (!requested) {
        DWORD result = wait_one("phase2_wait", process.thread, remaining(deadline));
        if (result == WAIT_FAILED) {
            return finish("observer-failure", 0);
        }

        initial_retired = result == WAIT_SIGNALLED;
    }

    fact("initial_retired", (Word)initial_retired);
    if (initial_retired) {
        DWORD code = 0;
        fact("initial_retired_ms", GetTickCount64() - start);
        if (exit_code_thread("initial-exit-code", process.thread, &code)) {
            fact("initial_exit", code);
        }

        DWORD probe = wait_one("process_probe", process.process, 0);
        if (observer_failed) {
            return finish("observer-failure", 0);
        }

        int alive = probe == WAIT_TIMEOUT;
        fact("process_alive_at_initial_retirement", (Word)alive);
        if (alive) {
            live_threads("threads_at_initial_retirement");
        }

        if (action == ACTION_RELEASE && alive) {
            fact("released", (Word)set_event("set-release", release_event));
        }

        if (observer_failed) {
            return finish("observer-failure", 0);
        }
    }

    /* Phase 3: the end of the process, or its survival through the horizon. */
    DWORD result =
        wait_one("phase3_wait", process.process, requested ? CLEANUP_MS : remaining(deadline));
    if (result == WAIT_FAILED) {
        return finish("observer-failure", 0);
    }

    if (result == WAIT_TIMEOUT) {
        if (requested) {
            failure("terminate-unconfirmed", WAIT_TIMEOUT);
            return finish("observer-failure", 0);
        }

        live_threads("threads_at_horizon");
        return finish("survived-horizon", 0);
    }

    DWORD code = 0;
    fact("process_ended_ms", GetTickCount64() - start);
    if (exit_code_process("process-exit-code", &code)) {
        fact("process_exit", code);
    }

    return finish(requested ? "terminated-by-request" : "exited", 1);
}
