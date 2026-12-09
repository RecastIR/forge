/* CI.4c lifecycle research fixtures (docs/research/entry-lifecycle-semantics.md).
 *
 * Each variant is selected with -D and linked by tests/fixtures/generate.py from the admission
 * manifest tests/differential/reference/entry-lifecycle/manifest.json. These images deliberately
 * end their initial thread in different ways, so they are never routed through the generator's
 * process-exit entry and never join an ordinary reference list.
 *
 * Records are fixed 16-byte rows {u32 tag word, u32 thread, u64 value} written with WriteFile to
 * the standard error handle, which the observer redirects to its record file. Standard output stays
 * free for msvcrt's stream. Threaded variants receive a per-launch event name prefix as their last
 * command-line token. They order their phases only through events, never through sleeps.
 */
typedef unsigned int DWORD;
typedef unsigned long long Word;
typedef void *Handle;
typedef int (*Handler)(void);
#define IMPORT __declspec(dllimport)
#define WINAPI __stdcall
#define INFINITE 0xffffffffu

IMPORT Handle WINAPI GetStdHandle(DWORD);
IMPORT int WINAPI WriteFile(Handle, const void *, DWORD, DWORD *, void *);
IMPORT void WINAPI ExitProcess(DWORD);

enum Tag {
    TAG_START = 1,
    TAG_THREAD = 2,
    TAG_WORKER = 3,
    TAG_READY = 4,
    TAG_SEEN_INITIAL_EXIT = 5,
    TAG_SEEN_PROCESS_EXIT = 6,
    TAG_HEARTBEAT = 7,
    TAG_WORKER_RETURN = 8,
    TAG_ONEXIT = 9,
    TAG_MAIN_RETURN = 10,
    TAG_INITIAL_TERMINAL = 11,
    TAG_FAULTING = 12,
    TAG_DLL = 20,
};

#if defined(THREADS) || defined(DLL_IMAGE)
IMPORT DWORD WINAPI GetCurrentThreadId(void);
#define THREAD_ID() GetCurrentThreadId()
#else
#define THREAD_ID() 0u
#endif

/* The word {tag:8, stream:8, sequence:16}. Each stream numbers its own records from 0, so the
 * driver can tell a lost record from a complete stream. Every stream has exactly one writer at a
 * time, so a plain increment suffices and no fixture depends on atomic instruction support:
 *   0  the executable's initial thread;
 *   1  the DLL, whose notifications the loader lock serialises;
 *   2  the executable's other thread (threaded variants start exactly one worker).
 * A failed write ends the process with RECORD_FAILURE_STATUS, which the driver classifies as a
 * publication failure, never as a lifecycle result. */
#define RECORD_FAILURE_STATUS 111u

static DWORD sequences[3];
#if defined(DLL_IMAGE)
#define RECORD_STREAM() 1u
#elif defined(THREADS)
static DWORD initial_thread_id;
#define RECORD_STREAM() (GetCurrentThreadId() == initial_thread_id ? 0u : 2u)
#else
#define RECORD_STREAM() 0u
#endif

static void record(DWORD tag, Word value) {
    DWORD stream = RECORD_STREAM();
    DWORD number = sequences[stream]++;

    struct {
        DWORD tag;
        DWORD thread;
        Word value;
    } row = {tag | stream << 8 | (number & 0xFFFFu) << 16, THREAD_ID(), value};

    DWORD written = 0;

    if (!WriteFile(GetStdHandle((DWORD)-12), &row, sizeof(row), &written, 0) ||
        written != sizeof(row)) {
        ExitProcess(RECORD_FAILURE_STATUS);
    }
}

#if defined(DLL_IMAGE)
/* Every notification is recorded with its reason and whether lpReserved was non-null. For
 * DLL_PROCESS_DETACH a non-null value means that the process is terminating. */
int WINAPI dll_entry(Handle instance, DWORD reason, void *reserved) {
    (void)instance;
    record(TAG_DLL, reason | (reserved ? 0x100u : 0u));
    return 1;
}

__declspec(dllexport) int lifecycle_mark(void) { return 1; }
#else

#if defined(CRT) || defined(ONEXIT) || defined(MSVCRT_RETURN)
IMPORT int puts(const char *);
IMPORT Handler _onexit(Handler);
IMPORT void exit(int);
IMPORT int __getmainargs(int *, char ***, char ***, int, int *);

static int on_exit_handler(void) {
    record(TAG_ONEXIT, 0);
    return 0;
}
#endif

#if defined(DLL_HOST)
IMPORT int lifecycle_mark(void);
#endif

#if defined(EXIT_THREAD)
IMPORT void WINAPI ExitThread(DWORD);
#endif

#if defined(THREADS)
typedef DWORD(WINAPI *Start)(void *);
IMPORT Handle WINAPI CreateThread(void *, Word, Start, void *, DWORD, DWORD *);
IMPORT Handle WINAPI CreateEventW(void *, int, int, const unsigned short *);
IMPORT Handle WINAPI OpenEventW(DWORD, int, const unsigned short *);
IMPORT int WINAPI SetEvent(Handle);
IMPORT DWORD WINAPI WaitForSingleObject(Handle, DWORD);
IMPORT Handle WINAPI GetCurrentProcess(void);
IMPORT Handle WINAPI GetCurrentThread(void);
IMPORT int WINAPI DuplicateHandle(Handle, Handle, Handle, Handle *, DWORD, int, DWORD);
IMPORT int WINAPI GetExitCodeThread(Handle, DWORD *);
IMPORT int WINAPI GetExitCodeProcess(Handle, DWORD *);
IMPORT unsigned short *WINAPI GetCommandLineW(void);

#define SYNCHRONIZE 0x00100000u
#define EVENT_MODIFY_STATE 0x0002u
#define THREAD_QUERY_LIMITED_INFORMATION 0x0800u

static Handle initial_thread;
static Handle worker_started;
static Handle worker_go;

/* Open "<prefix><suffix>", where the prefix is the last command-line token. Threads build
 * their names concurrently, so each uses its own buffer. */
static Handle open_event(const char *suffix) {
    unsigned short event_name[256];
    const unsigned short *line = GetCommandLineW();
    const unsigned short *token = line;
    for (const unsigned short *cursor = line; *cursor; ++cursor) {
        if (*cursor == ' ' && cursor[1] && cursor[1] != ' ') {
            token = cursor + 1;
        }
    }

    unsigned int length = 0;
    while (token[length] && token[length] != ' ' && length < 200) {
        event_name[length] = token[length];
        ++length;
    }

    for (unsigned int i = 0; suffix[i]; ++i) {
        event_name[length++] = (unsigned short)suffix[i];
    }

    event_name[length] = 0;
    Handle event = OpenEventW(SYNCHRONIZE | EVENT_MODIFY_STATE, 0, event_name);
    if (!event) {
        ExitProcess(112);
    }

    return event;
}

static void wait(Handle object) {
    if (WaitForSingleObject(object, INFINITE) != 0) {
        ExitProcess(113);
    }
}

/* Record what this thread can observe about the initial thread and its own process. */
static void observe_initial(void) {
    DWORD code = 0;

    wait(initial_thread);
    if (!GetExitCodeThread(initial_thread, &code)) {
        ExitProcess(114);
    }

    record(TAG_SEEN_INITIAL_EXIT, code);
    if (!GetExitCodeProcess(GetCurrentProcess(), &code)) {
        ExitProcess(115);
    }

    record(TAG_SEEN_PROCESS_EXIT, code);
}

static DWORD WINAPI worker(void *argument) {
    (void)argument;
    record(TAG_THREAD, 0);
    SetEvent(worker_started);

#if defined(WORKER_ACTIVE)
    /* The initial thread retires while this thread keeps running. */
    observe_initial();
    for (Word beat = 1; beat <= 3; ++beat) {
        record(TAG_HEARTBEAT, beat);
    }

    record(TAG_WORKER_RETURN, WORKER_STATUS);
    return WORKER_STATUS;
#elif defined(WORKER_FAULT)
    wait(worker_go);
    record(TAG_FAULTING, 0);
    *(volatile int *)0 = 1;
    return 0;
#else
    /* Blocked until the observer sets the release event, which some cases never do. */
    wait(open_event("-release"));
#if defined(WORKER_STATUS)
    observe_initial();
    record(TAG_WORKER_RETURN, WORKER_STATUS);
    return WORKER_STATUS;
#else
    return 0;
#endif
#endif
}

/* Start one worker and return only after it runs, so its DLL_THREAD_ATTACH has completed. */
static void start_worker(void) {
    if (!DuplicateHandle(GetCurrentProcess(), GetCurrentThread(), GetCurrentProcess(),
                         &initial_thread, SYNCHRONIZE | THREAD_QUERY_LIMITED_INFORMATION, 0, 0)) {
        ExitProcess(116);
    }

    worker_started = CreateEventW(0, 1, 0, 0);
    worker_go = CreateEventW(0, 1, 0, 0);
    if (!worker_started || !worker_go) {
        ExitProcess(117);
    }

    DWORD id = 0;
    if (!CreateThread(0, 0, worker, 0, 0, &id)) {
        ExitProcess(118);
    }

    record(TAG_WORKER, id);
    wait(worker_started);
}

/* Signal the observer and continue only after it has opened every reported worker, so the
 * workers' exit codes stay observable even when the next step ends the process. */
static void ready(void) {
    Handle proceed = open_event("-proceed");

    record(TAG_READY, 0);
    if (!SetEvent(open_event("-ready"))) {
        ExitProcess(119);
    }

    wait(proceed);
}
#endif

#if defined(CRT)
static int program_main(void) {
    if (!_onexit(on_exit_handler)) {
        return 120;
    }

#if defined(THREADS)
    start_worker();
    ready();
#endif
    puts("main");
    record(TAG_MAIN_RETURN, INITIAL_STATUS);
    return INITIAL_STATUS;
}

/* The conventional msvcrt startup shape: arguments, main, then exit with main's result. */
int entry(void) {
    int argc = 0;
    int mode = 0;
    char **argv = 0;
    char **env = 0;

#if defined(THREADS)
    initial_thread_id = GetCurrentThreadId();
#endif
    record(TAG_START, 0);
    if (__getmainargs(&argc, &argv, &env, 0, &mode) < 0) {
        ExitProcess(121);
    }

    exit(program_main());
    return 122;
}
#else
Word entry(void) {
#if defined(THREADS)
    initial_thread_id = GetCurrentThreadId();
#endif
    record(TAG_START, 0);

#if defined(DLL_HOST)
    if (!lifecycle_mark()) {
        return 123;
    }
#endif

#if defined(ONEXIT)
    if (!_onexit(on_exit_handler)) {
        return 120;
    }
#endif

#if defined(ONEXIT) || defined(MSVCRT_RETURN)
    puts("probe");
#endif

#if defined(THREADS)
    start_worker();
    ready();
#endif

#if defined(WORKER_FAULT) || defined(HOLD_INITIAL)
    SetEvent(worker_go);
    /* The initial thread stays blocked: the process ends by a fault or by the observer. */
    wait(open_event("-release"));
    return 124;
#else
    record(TAG_INITIAL_TERMINAL, INITIAL_STATUS);
#if defined(EXIT_THREAD)
    ExitThread((DWORD)INITIAL_STATUS);
    return 125;
#elif defined(EXIT_PROCESS)
    ExitProcess((DWORD)INITIAL_STATUS);
    return 126;
#else
    /* A raw return from the PE entry point: the case this family characterises. */
    return INITIAL_STATUS;
#endif
#endif
}
#endif
#endif
