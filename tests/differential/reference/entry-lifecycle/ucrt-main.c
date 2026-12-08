/* CI.4c L07u: a conventional MSVC/UCRT program whose main returns while another thread is
 * blocked (docs/research/entry-lifecycle-semantics.md). The research workflow builds it with the
 * runner's MSVC; it is comparative evidence for the SDK-free msvcrt startup of L07b and never an
 * ordinary reference. Records use the lifecycle fixtures' 16-byte format on standard error, and the
 * ready/proceed handshake of tests/fixtures/lifecycle/lifecycle.c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <windows.h>

static wchar_t prefix[200];

static DWORD initial_thread_id;
static LONG sequences[3];

/* The lifecycle fixtures' tag word {tag:8, stream:8, sequence:16}: stream 0 is the initial thread
 * and stream 2 the worker. Each stream has one writer, so the counters need no atomics. */
static void record(DWORD tag, unsigned long long value) {
    DWORD stream = GetCurrentThreadId() == initial_thread_id ? 0u : 2u;
    DWORD number = (DWORD)sequences[stream]++;

    struct {
        DWORD tag;
        DWORD thread;
        unsigned long long value;
    } row = {tag | stream << 8 | (number & 0xFFFFu) << 16, GetCurrentThreadId(), value};

    DWORD written = 0;

    if (!WriteFile(GetStdHandle(STD_ERROR_HANDLE), &row, sizeof(row), &written, NULL) ||
        written != sizeof(row)) {
        ExitProcess(111);
    }
}

static HANDLE open_event(const wchar_t *suffix) {
    wchar_t name[256];

    if (swprintf(name, 256, L"%ls%ls", prefix, suffix) < 0) {
        ExitProcess(112);
    }

    HANDLE event = OpenEventW(SYNCHRONIZE | EVENT_MODIFY_STATE, FALSE, name);
    if (!event) {
        ExitProcess(112);
    }

    return event;
}

static void on_exit(void) { record(9, 0); }

static DWORD WINAPI worker(void *started) {
    record(2, 0);
    SetEvent(started);
    WaitForSingleObject(open_event(L"-release"), INFINITE);
    return 0;
}

int wmain(int argc, wchar_t **argv) {
    initial_thread_id = GetCurrentThreadId();
    record(1, 0);
    if (argc < 2 || wcslen(argv[argc - 1]) >= 200 || atexit(on_exit)) {
        return 120;
    }

    wcscpy_s(prefix, 200, argv[argc - 1]);
    HANDLE started = CreateEventW(NULL, TRUE, FALSE, NULL);
    DWORD id = 0;
    if (!started || !CreateThread(NULL, 0, worker, started, 0, &id)) {
        return 118;
    }

    record(3, id);
    WaitForSingleObject(started, INFINITE);
    HANDLE proceed = open_event(L"-proceed");
    record(4, 0);
    SetEvent(open_event(L"-ready"));
    WaitForSingleObject(proceed, INFINITE);
    puts("main");
    record(10, 7);
    return 7;
}
