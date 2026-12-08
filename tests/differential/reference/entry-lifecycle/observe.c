/* CI.4c lifecycle observer (docs/research/entry-lifecycle-semantics.md).
 *
 * observe.exe FIXTURE RECORDS STDOUT EVENT-PREFIX ACTION HORIZON-MS OBSERVATION
 *
 * Starts FIXTURE suspended with standard error redirected to RECORDS and standard output to
 * STDOUT, keeps the initial thread's handle from CreateProcessW and observes, independently of
 * the guest's own records:
 *   1. the guest's ready event, or the end of its initial thread or process. A threaded guest
 *      waits at its ready point until the observer has opened its workers and set the proceed
 *      event;
 *   2. the retirement of the initial thread and its exit code, and whether the process is still
 *      running at that moment, with the live thread identities;
 *   3. the end of the process before HORIZON-MS, or its survival, after which the observer
 *      terminates it and confirms the termination.
 * ACTION is none, release-after-initial (set the release event once the initial thread retired
 * and the process is still running) or terminate-after-ready (TerminateProcess with 0xE1).
 * Worker threads named in the guest's records are opened at the ready point, so their exit codes
 * remain readable after they end.
 *
 * OBSERVATION receives one key=value line per fact; the driver (entry_lifecycle.py) decodes it.
 * A surviving process is reported as outcome=survived-horizon. The observer itself always ends
 * through the generator's process-exit entry: 0 for a complete observation, 2 for an observer
 * failure and 3 when the guest's termination could not be confirmed.
 */
typedef unsigned int DWORD;
typedef unsigned long long Word;
typedef void *Handle;
#define IMPORT __declspec(dllimport)
#define WINAPI __stdcall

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

#define INVALID_HANDLE ((Handle)(Word) - 1)
#define WAIT_TIMEOUT 258u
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
/* SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX, inherited by the guest.
 */
#define ERROR_MODE 0x8003u
#define REQUESTED_STATUS 0xE1u
#define CLEANUP_STATUS 0xF1u
#define CLEANUP_MS 10000u
#define MAX_WORKERS 8
#define TAG_WORKER 3u

enum Action { ACTION_NONE, ACTION_RELEASE, ACTION_TERMINATE };

/* Static storage keeps every frame below the stack-probe threshold. */
static unsigned short arguments[7][512];
static unsigned short command[1200];
static unsigned short event_name[600];
static char report[8192];
static DWORD report_length;
static unsigned char records[4096];
static Handle workers[MAX_WORKERS];
static DWORD worker_ids[MAX_WORKERS];
static DWORD worker_count;
static int observer_failed;

static void append(const char *text) {
    while (*text && report_length < sizeof(report) - 1) {
        report[report_length++] = *text++;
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

static void failure(const char *step) {
    observer_failed = 1;
    append("observer_failure=");
    append(step);
    append(":");
    append_number(GetLastError());
    append("\n");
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

        unsigned short *out = count >= 0 && count < 7 ? arguments[count] : 0;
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

static Word parse_number(const unsigned short *text) {
    Word value = 0;

    while (*text >= '0' && *text <= '9') {
        value = value * 10 + (Word)(*text++ - '0');
    }

    return value;
}

static int equals(const unsigned short *text, const char *literal) {
    while (*literal && *text == (unsigned short)*literal) {
        ++text;
        ++literal;
    }

    return !*literal && !*text;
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
    return CreateEventW(0, 1, 0, event_name);
}

static Handle create_output(const unsigned short *path) {
    Security inherit = {sizeof(Security), 0, 1};
    return CreateFileW(path, GENERIC_WRITE, SHARE_ALL, &inherit, CREATE_ALWAYS, 0, 0);
}

static DWORD remaining(Word deadline) {
    Word now = GetTickCount64();
    return now >= deadline ? 0u : (DWORD)(deadline - now);
}

/* Report the process's live thread identities and whether the initial thread is among them. */
static void live_threads(const char *key, DWORD process_id, DWORD initial_id) {
    Handle snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
    ThreadEntry entry = {sizeof(ThreadEntry), 0, 0, 0, 0, 0, 0};
    Word count = 0;
    int initial_live = 0;

    if (snapshot == INVALID_HANDLE) {
        failure("thread-snapshot");
        return;
    }

    append(key);
    append("_ids=");
    for (int more = Thread32First(snapshot, &entry); more; more = Thread32Next(snapshot, &entry)) {
        if (entry.owner_process_id != process_id) {
            continue;
        }

        append(count ? "," : "");
        append_number(entry.thread_id);
        initial_live |= entry.thread_id == initial_id;
        ++count;
    }

    append("\n");
    CloseHandle(snapshot);
    append(key);
    append("_count=");
    append_number(count);
    append("\n");
    append(key);
    append("_initial_live=");
    append_number((Word)initial_live);
    append("\n");
}

/* Open every worker that the guest has reported so far in its record file. */
static void open_workers(void) {
    Handle file = CreateFileW(arguments[1], GENERIC_READ, SHARE_ALL, 0, OPEN_EXISTING, 0, 0);
    DWORD size = 0;

    if (file == INVALID_HANDLE) {
        failure("open-records");
        return;
    }

    if (!ReadFile(file, records, sizeof(records), &size, 0)) {
        failure("read-records");
    }

    CloseHandle(file);
    for (DWORD offset = 0; offset + 16 <= size && worker_count < MAX_WORKERS; offset += 16) {
        const DWORD *row = (const DWORD *)(records + offset);
        if (row[0] != TAG_WORKER) {
            continue;
        }

        worker_ids[worker_count] = row[2];
        workers[worker_count] =
            OpenThread(SYNCHRONIZE | THREAD_QUERY_LIMITED_INFORMATION, 0, row[2]);
        if (!workers[worker_count]) {
            failure("open-worker");
        }

        ++worker_count;
    }
}

static int publish(void) {
    Handle file = create_output(arguments[6]);
    DWORD written = 0;

    if (file == INVALID_HANDLE) {
        return 2;
    }

    int complete = WriteFile(file, report, report_length, &written, 0) && written == report_length;
    complete = CloseHandle(file) && complete;
    return complete ? 0 : 2;
}

int entry(void) {
    if (parse_arguments() != 7) {
        append("observer_failure=usage:0\n");
        publish();
        return 64;
    }

    enum Action action = equals(arguments[4], "release-after-initial")   ? ACTION_RELEASE
                         : equals(arguments[4], "terminate-after-ready") ? ACTION_TERMINATE
                                                                         : ACTION_NONE;
    Word horizon = parse_number(arguments[5]);
    fact("schema_version", 1);
    fact("horizon_ms", horizon);
    fact("error_mode", ERROR_MODE);
    SetErrorMode(ERROR_MODE);

    Handle record_file = create_output(arguments[1]);
    Handle output_file = create_output(arguments[2]);
    Handle ready = create_event("-ready");
    Handle release = create_event("-release");
    Handle proceed = create_event("-proceed");
    if (record_file == INVALID_HANDLE || output_file == INVALID_HANDLE || !ready || !release ||
        !proceed) {
        failure("setup");
        publish();
        return 2;
    }

    unsigned int length = 0;
    command[length++] = '"';
    length = copy(command, length, arguments[0]);
    command[length++] = '"';
    command[length++] = ' ';
    copy(command, length, arguments[3]);

    StartupInfo startup = {sizeof(StartupInfo)};
    ProcessInfo process = {0};
    startup.flags = STARTF_USESTDHANDLES;
    startup.output = output_file;
    startup.error = record_file;
    if (!CreateProcessW(0, command, 0, 0, 1, CREATE_SUSPENDED, 0, 0, &startup, &process)) {
        failure("create-process");
        publish();
        return 2;
    }

    CloseHandle(record_file);
    CloseHandle(output_file);
    fact("initial_thread_id", process.thread_id);
    Word start = GetTickCount64();
    Word deadline = start + horizon;
    if (ResumeThread(process.thread) == (DWORD)-1) {
        failure("resume");
    }

    /* Phase 1: the guest's ready point, or an earlier end of its initial thread or process. */
    Handle first[3] = {ready, process.thread, process.process};
    DWORD woke = WaitForMultipleObjects(3, first, 0, remaining(deadline));
    fact("ready", woke == 0);
    if (woke == 0) {
        open_workers();
    }

    int requested = 0;
    if (action == ACTION_TERMINATE && woke == 0) {
        requested = TerminateProcess(process.process, REQUESTED_STATUS);
        fact("terminate_requested", (Word)requested);
        if (!requested) {
            failure("terminate");
        }
    } else if (woke == 0 && !SetEvent(proceed)) {
        failure("proceed");
    }

    /* Phase 2: retirement of the initial thread, observed through its own handle. */
    int initial_retired = 0;
    if (!requested && WaitForSingleObject(process.thread, remaining(deadline)) == 0) {
        DWORD code = 0;
        initial_retired = 1;
        fact("initial_retired_ms", GetTickCount64() - start);
        if (GetExitCodeThread(process.thread, &code)) {
            fact("initial_exit", code);
        } else {
            failure("initial-exit-code");
        }

        int alive = WaitForSingleObject(process.process, 0) == WAIT_TIMEOUT;
        fact("process_alive_at_initial_retirement", (Word)alive);
        if (alive) {
            live_threads("threads_at_initial_retirement", process.process_id, process.thread_id);
        }

        if (action == ACTION_RELEASE && alive) {
            fact("released", (Word)SetEvent(release));
        }
    }

    fact("initial_retired", (Word)initial_retired);

    /* Phase 3: the end of the process, or its survival through the horizon. */
    int ended =
        WaitForSingleObject(process.process, requested ? CLEANUP_MS : remaining(deadline)) == 0;
    int confirmed = ended;
    if (ended) {
        DWORD code = 0;
        append(requested ? "outcome=terminated-by-request\n" : "outcome=exited\n");
        fact("process_ended_ms", GetTickCount64() - start);
        if (GetExitCodeProcess(process.process, &code)) {
            fact("process_exit", code);
        } else {
            failure("process-exit-code");
        }
    } else {
        append("outcome=survived-horizon\n");
        live_threads("threads_at_horizon", process.process_id, process.thread_id);
        fact("cleanup_requested", (Word)TerminateProcess(process.process, CLEANUP_STATUS));
        confirmed = WaitForSingleObject(process.process, CLEANUP_MS) == 0;
        fact("cleanup_confirmed", (Word)confirmed);
    }

    /* Thread exit codes are read only after the process has ended. */
    if (confirmed) {
        DWORD code = 0;
        if (GetExitCodeThread(process.thread, &code)) {
            fact("initial_final_exit", code);
        }

        for (DWORD i = 0; i < worker_count; ++i) {
            if (workers[i] && GetExitCodeThread(workers[i], &code)) {
                append("worker_exit.");
                append_number(worker_ids[i]);
                append("=");
                append_number(code);
                append("\n");
            }
        }
    }

    for (DWORD i = 0; i < worker_count; ++i) {
        if (workers[i]) {
            CloseHandle(workers[i]);
        }
    }

    CloseHandle(process.thread);
    CloseHandle(process.process);
    int status = observer_failed ? 2 : confirmed ? 0 : 3;
    fact("observer_status", (Word)status);
    return publish() ? 2 : status;
}
