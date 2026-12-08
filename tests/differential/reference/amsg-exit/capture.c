// Reference observer for bounded, repository-owned console probes on Windows and Wine.
//
// Exit status: the observed status is in observation.txt, never in this process's
// own status. 0 = observed; 2 = observer operation failed; 3 = the child did not
// terminate within CHILD_DEADLINE_MS; 64 = invalid arguments. lifecycle.txt records
// the wait, termination and stream-drain results of every run.
#define WIN32_LEAN_AND_MEAN
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <windows.h>

enum {
    OBSERVER_FAILURE = 2,
    CHILD_NOT_TERMINATED = 3,
    USAGE = 64,
    CHILD_DEADLINE_MS = 12000,
    CLEANUP_DEADLINE_MS = 5000,
};

static void fail(const char *operation) {
    DWORD error = GetLastError();
    fprintf(stderr, "%s failed %lu\n", operation, error);
    exit(OBSERVER_FAILURE);
}

static void path(char *destination, const char *directory, const char *name) {
    if (snprintf(destination, MAX_PATH, "%s\\%s", directory, name) >= MAX_PATH) {
        exit(USAGE);
    }
}

static FILE *output(const char *directory, const char *name) {
    char filename[MAX_PATH];
    path(filename, directory, name);
    FILE *stream = fopen(filename, "wb");
    if (!stream) {
        fail("fopen");
    }
    return stream;
}

static HANDLE screen(DWORD access, SECURITY_ATTRIBUTES *inherit) {
    return CreateFileW(L"CONOUT$", access, FILE_SHARE_READ | FILE_SHARE_WRITE, inherit,
                       OPEN_EXISTING, 0, NULL);
}

static void snapshot(const char *directory, const char *name, FILE *meta) {
    HANDLE console = screen(GENERIC_READ | GENERIC_WRITE, NULL);
    CONSOLE_SCREEN_BUFFER_INFO info;
    if (console == INVALID_HANDLE_VALUE || !GetConsoleScreenBufferInfo(console, &info)) {
        fail("GetConsoleScreenBufferInfo");
    }
    fprintf(meta, "%s size=%d,%d cursor=%d,%d\n", name, info.dwSize.X, info.dwSize.Y,
            info.dwCursorPosition.X, info.dwCursorPosition.Y);
    FILE *file = output(directory, name);
    // Store the first twelve complete screen rows, as native UTF-16LE cells.
    DWORD count = (DWORD)info.dwSize.X * (info.dwSize.Y < 12 ? info.dwSize.Y : 12);
    WCHAR *cells = calloc(count, sizeof(*cells));
    DWORD n;
    if (!cells || !ReadConsoleOutputCharacterW(console, cells, count, (COORD){0, 0}, &n) ||
        n != count || fwrite(cells, sizeof(*cells), n, file) != n || fclose(file) != 0) {
        fail("ReadConsoleOutputCharacterW");
    }
    free(cells);
    CloseHandle(console);
}

// Each pipe is drained while the child runs, so a child that writes more than
// the pipe buffer is never blocked by its observer.
struct drain {
    HANDLE input;
    FILE *file;
    const char *operation;
    DWORD error;
};

static DWORD WINAPI capture_pipe(void *argument) {
    struct drain *drain = argument;
    char data[512];
    DWORD n;
    for (;;) {
        if (!ReadFile(drain->input, data, sizeof(data), &n, NULL)) {
            if (GetLastError() != ERROR_BROKEN_PIPE) {
                drain->operation = "ReadFile(pipe)";
                drain->error = GetLastError();
            }
            break;
        }
        if (n == 0) {
            break;
        }
        if (fwrite(data, 1, n, drain->file) != n) {
            drain->operation = "fwrite(pipe)";
            break;
        }
    }
    if (fclose(drain->file) != 0 && !drain->operation) {
        drain->operation = "fclose(pipe)";
    }
    CloseHandle(drain->input);
    return 0;
}

static int marker(void) {
    static const char text[] = "CONOUT control!";
    HANDLE console = screen(GENERIC_WRITE, NULL);
    DWORD written = 0;
    BOOL ok = WriteConsoleA(console, text, sizeof(text) - 1, &written, NULL);
    CloseHandle(console);
    return (ok && written == sizeof(text) - 1) ? 77 : 78;
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "--marker")) {
        return marker();
    }
    if (argc == 3 && !strcmp(argv[1], "--error")) {
        // Additional error IDs go to the installed DLL on this machine.
        HMODULE crt = GetModuleHandleA("msvcrt.dll");
        void(__cdecl * fatal)(int) =
            (void(__cdecl *)(int))(void *)GetProcAddress(crt, "_amsg_exit");
        if (!fatal) {
            fail("GetProcAddress");
        }
        fatal(atoi(argv[2]));
        return 42;
    }
    if (argc < 4 || argc > 6) {
        return USAGE;
    }
    const char *program = argv[1], *mode = argv[2], *directory = argv[3];
    // Wine's Unix terminal presents a stream, whereas AllocConsole on Windows exposes cells.
    int terminal = !strcmp(mode, "terminal") || !strcmp(mode, "terminal-pipe");
    int attached = terminal || !strcmp(mode, "console") || !strcmp(mode, "console-pipe");
    int broken = !strcmp(mode, "broken-pipe");
    int pipes =
        !strcmp(mode, "pipe") || !strcmp(mode, "console-pipe") || !strcmp(mode, "terminal-pipe");
    // Abort runs detached, with an observable stdout even when stderr is unavailable.
    int absent_error = !strcmp(mode, "absent-stderr");
    int broken_error = !strcmp(mode, "broken-stderr");
    int merged = !strcmp(mode, "merged");
    int files = !strcmp(mode, "file") || absent_error || broken_error || merged;
    if (!attached && !pipes && !broken && !files && strcmp(mode, "invalid")) {
        return USAGE;
    }
    if (!CreateDirectoryA(directory, NULL) && GetLastError() != ERROR_ALREADY_EXISTS) {
        fail("CreateDirectory");
    }
    FILE *meta = output(directory, "observation.txt");
    if (attached && !terminal) {
        FreeConsole();
        if (!AllocConsole()) {
            fail("AllocConsole");
        }
        HANDLE console = screen(GENERIC_READ | GENERIC_WRITE, NULL);
        if (console == INVALID_HANDLE_VALUE || !SetConsoleCursorPosition(console, (COORD){0, 0})) {
            fail("SetConsoleCursorPosition");
        }
        CloseHandle(console);
        snapshot(directory, "before.utf16le", meta);
    }
    SECURITY_ATTRIBUTES inherit = {sizeof(inherit), NULL, TRUE};
    STARTUPINFOA startup = {0};
    startup.cb = sizeof(startup);
    startup.dwFlags = STARTF_USESTDHANDLES;
    startup.hStdInput = CreateFileA("NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                                    &inherit, OPEN_EXISTING, 0, NULL);
    if (startup.hStdInput == INVALID_HANDLE_VALUE) {
        fail("open NUL");
    }
    HANDLE child[2], readers[2] = {NULL, NULL};
    const char *streams[] = {"stdout.bin", "stderr.bin"};
    for (int i = 0; i < 2; ++i) {
        if (i == 1 && absent_error) {
            child[i] = NULL;
        } else if (i == 1 && merged) {
            if (!DuplicateHandle(GetCurrentProcess(), child[0], GetCurrentProcess(), &child[i], 0,
                                 TRUE, DUPLICATE_SAME_ACCESS)) {
                fail("duplicate merged output");
            }
        } else if (pipes || broken || (i == 1 && broken_error)) {
            if (!CreatePipe(&readers[i], &child[i], &inherit, 0) ||
                !SetHandleInformation(readers[i], HANDLE_FLAG_INHERIT, 0)) {
                fail("CreatePipe");
            }
            if (broken || broken_error) {
                CloseHandle(readers[i]);
            }
        } else if (files) {
            char name[MAX_PATH];
            path(name, directory, streams[i]);
            child[i] = CreateFileA(name, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE,
                                   &inherit, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
            if (child[i] == INVALID_HANDLE_VALUE) {
                fail("CreateFile(stream)");
            }
        } else if (attached) {
            child[i] = screen(GENERIC_WRITE, &inherit);
            if (child[i] == INVALID_HANDLE_VALUE) {
                fail("open CONOUT$");
            }
        } else {
            child[i] = INVALID_HANDLE_VALUE;
        }
    }
    startup.hStdOutput = child[0];
    startup.hStdError = child[1];
    PROCESS_INFORMATION process = {0};
    char command[2 * MAX_PATH];
    if (snprintf(command, sizeof(command), "\"%s\" %s %s", program, argc > 4 ? argv[4] : "",
                 argc > 5 ? argv[5] : "") >= (int)sizeof(command)) {
        return USAGE;
    }
    if (!CreateProcessA(program, command, NULL, NULL, TRUE, attached ? 0 : DETACHED_PROCESS, NULL,
                        NULL, &startup, &process)) {
        fail("CreateProcess");
    }
    for (int i = 0; i < 2; ++i) {
        if (child[i] && child[i] != INVALID_HANDLE_VALUE) {
            CloseHandle(child[i]);
        }
    }
    CloseHandle(startup.hStdInput);
    CloseHandle(process.hThread);
    struct drain drains[2] = {{0}};
    HANDLE drainers[2];
    if (pipes) {
        for (int i = 0; i < 2; ++i) {
            drains[i].input = readers[i];
            drains[i].file = output(directory, streams[i]);
            drainers[i] = CreateThread(NULL, 0, capture_pipe, &drains[i], 0, NULL);
            if (!drainers[i]) {
                fail("CreateThread(pipe)");
            }
        }
    }
    FILE *lifecycle = output(directory, "lifecycle.txt");
    ULONGLONG started = GetTickCount64();
    DWORD waited = WaitForSingleObject(process.hProcess, CHILD_DEADLINE_MS);
    DWORD wait_error = waited == WAIT_FAILED ? GetLastError() : 0;
    // The wait is bounded by CHILD_DEADLINE_MS, so the elapsed time fits in a DWORD.
    fprintf(lifecycle, "child_wait=%lu error=%lu elapsed_ms=%lu\n", waited, wait_error,
            (DWORD)(GetTickCount64() - started));
    if (waited != WAIT_OBJECT_0) {
        // Record the termination itself: its result and whether it took effect.
        BOOL terminated = TerminateProcess(process.hProcess, 0xf0);
        DWORD terminate_error = terminated ? 0 : GetLastError();
        DWORD confirmed = WaitForSingleObject(process.hProcess, CLEANUP_DEADLINE_MS);
        fprintf(lifecycle, "terminate=%d error=%lu confirmed_wait=%lu\n", terminated,
                terminate_error, confirmed);
        fclose(lifecycle);
        fprintf(stderr, "child did not terminate within %d ms (wait result %lu, error %lu)\n",
                CHILD_DEADLINE_MS, waited, wait_error);
        exit(CHILD_NOT_TERMINATED);
    }
    DWORD status;
    if (!GetExitCodeProcess(process.hProcess, &status)) {
        fail("GetExitCodeProcess");
    }
    CloseHandle(process.hProcess);
    fprintf(meta, "exit=%lu\n", status);
    if (pipes) {
        DWORD drained = WaitForMultipleObjects(2, drainers, TRUE, CLEANUP_DEADLINE_MS);
        fprintf(lifecycle, "stream_wait=%lu\n", drained);
        if (drained != WAIT_OBJECT_0) {
            fclose(lifecycle);
            fprintf(stderr, "streams did not reach EOF within %d ms after exit\n",
                    CLEANUP_DEADLINE_MS);
            exit(OBSERVER_FAILURE);
        }
        for (int i = 0; i < 2; ++i) {
            CloseHandle(drainers[i]);
            if (drains[i].operation) {
                SetLastError(drains[i].error);
                fail(drains[i].operation);
            }
        }
    }
    if (fclose(lifecycle) != 0) {
        fail("fclose(lifecycle)");
    }
    if (attached && !terminal) {
        snapshot(directory, "after.utf16le", meta);
    }
    return fclose(meta) != 0;
}
