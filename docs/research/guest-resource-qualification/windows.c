#define WIN32_LEAN_AND_MEAN
#define _CRT_SECURE_NO_WARNINGS

#include <windows.h>
#include <winsock2.h>

#include <fcntl.h>
#include <io.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

/* Original Win32 + dynamically linked UCRT fixture; not a Forge program. */
static void require(int condition, const char *operation) {
    if (!condition) {
        fprintf(stderr, "precondition failed: %s (GetLastError=%lu, WSAGetLastError=%d)\n",
                operation, GetLastError(), WSAGetLastError());
        exit(2);
    }
}

static void result(const char *id, const char *name, int passed, const char *facts) {
    printf("{\"id\":\"%s\",\"name\":\"%s\",\"passed\":%s,\"facts\":%s}\n", id, name,
           passed ? "true" : "false", passed ? facts : "{}");

    if (!passed) {
        exit(1);
    }
}

static HANDLE duplicate(HANDLE source, DWORD access, DWORD options) {
    HANDLE target = NULL;
    require(DuplicateHandle(GetCurrentProcess(), source, GetCurrentProcess(), &target, access,
                            FALSE, options),
            "DuplicateHandle");
    return target;
}

static HANDLE open_file(const wchar_t *name, DWORD disposition) {
    HANDLE file = CreateFileW(name, GENERIC_READ | GENERIC_WRITE,
                              FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL,
                              disposition, FILE_ATTRIBUTE_NORMAL, NULL);
    require(file != INVALID_HANDLE_VALUE, "CreateFileW");
    return file;
}

static char read_byte(HANDLE file) {
    char byte = 0;
    DWORD count = 0;
    require(ReadFile(file, &byte, 1, &count, NULL) && count == 1, "ReadFile byte");
    return byte;
}

static void close_owned(HANDLE handle) {
    require(CloseHandle(handle), "CloseHandle owned real handle");
}

static void files(void) {
    HANDLE first = open_file(L"file.bin", CREATE_NEW);
    DWORD count = 0;
    require(WriteFile(first, "abcd", 4, &count, NULL) && count == 4, "seed file");
    LARGE_INTEGER zero;
    zero.QuadPart = 0;
    require(SetFilePointerEx(first, zero, NULL, FILE_BEGIN), "rewind file");
    HANDLE copy = duplicate(first, 0, DUPLICATE_SAME_ACCESS);
    char original_byte = read_byte(first);
    char duplicate_byte = read_byte(copy);
    result("IO-R01", "duplicate-position", original_byte == 'a' && duplicate_byte == 'b',
           "{\"original_byte\":97,\"duplicate_byte\":98}");

    HANDLE independent = open_file(L"file.bin", OPEN_EXISTING);
    BY_HANDLE_FILE_INFORMATION first_identity = {0};
    BY_HANDLE_FILE_INFORMATION independent_identity = {0};
    require(GetFileInformationByHandle(first, &first_identity) &&
                GetFileInformationByHandle(independent, &independent_identity),
            "filesystem identities");
    LARGE_INTEGER position = {0};
    require(SetFilePointerEx(first, zero, &position, FILE_CURRENT), "shared position");
    result("IO-R02", "independent-open",
           read_byte(independent) == 'a' && position.QuadPart == 2 &&
               first_identity.dwVolumeSerialNumber == independent_identity.dwVolumeSerialNumber &&
               first_identity.nFileIndexHigh == independent_identity.nFileIndexHigh &&
               first_identity.nFileIndexLow == independent_identity.nFileIndexLow,
           "{\"same_filesystem_object\":true,\"shared_position\":2,\"independent_first_byte\":97}");
    close_owned(independent);
    close_owned(first);
    result("IO-R03", "close-one-reference", read_byte(copy) == 'c', "{\"remaining_byte\":99}");

    HANDLE reduced = duplicate(copy, FILE_GENERIC_READ, 0);
    char last = read_byte(reduced);
    BOOL wrote = WriteFile(reduced, "Z", 1, &count, NULL);
    DWORD write_error = GetLastError();
    result("IO-R04", "reduced-file-rights",
           last == 'd' && !wrote && write_error == ERROR_ACCESS_DENIED,
           "{\"read_succeeded\":true,\"write_error\":5}");
    close_owned(reduced);

    DWORD flags = 0;
    BOOL closed_valid = GetHandleInformation(reduced, &flags);
    DWORD closed_error = GetLastError();
    BOOL null_valid = GetHandleInformation(NULL, &flags);
    DWORD null_error = GetLastError();
    BOOL wrong_type = SetEvent(copy);
    DWORD type_error = GetLastError();
    HANDLE real_process = duplicate(GetCurrentProcess(), 0, DUPLICATE_SAME_ACCESS);
    BOOL pseudo_valid = GetProcessId(GetCurrentProcess()) == GetCurrentProcessId() &&
                        GetProcessId(real_process) == GetCurrentProcessId();
    result("IO-R05", "closed-null-pseudo-wrong-type",
           !closed_valid && closed_error == ERROR_INVALID_HANDLE && !null_valid &&
               null_error == ERROR_INVALID_HANDLE && !wrong_type &&
               type_error == ERROR_INVALID_HANDLE && pseudo_valid,
           "{\"closed_error\":6,\"null_error\":6,\"wrong_type_error\":6,\"pseudo_context_valid\":"
           "true}");
    close_owned(real_process);

    HANDLE mapping = CreateFileMappingW(copy, NULL, PAGE_READONLY, 0, 0, NULL);
    require(mapping != NULL, "CreateFileMappingW");
    const void *view = MapViewOfFile(mapping, FILE_MAP_READ, 0, 0, 4);
    require(view != NULL, "MapViewOfFile");
    close_owned(mapping);
    close_owned(copy);
    result("IO-R07", "mapping-after-close", memcmp(view, "abcd", 4) == 0,
           "{\"view_survived_file_and_mapping_handle_close\":true}");
    require(UnmapViewOfFile(view), "UnmapViewOfFile");
    require(DeleteFileW(L"file.bin"), "delete file");
}

static void reuse(void) {
    HANDLE first = CreateEventW(NULL, TRUE, FALSE, NULL);
    require(first != NULL, "create initial reuse event");
    uintptr_t old_value = (uintptr_t)first;
    close_owned(first);
    unsigned observed = 0;

    for (unsigned attempt = 0; attempt < 1024; ++attempt) {
        HANDLE next = CreateEventW(NULL, TRUE, FALSE, NULL);
        require(next != NULL, "create reuse event");

        if ((uintptr_t)next == old_value) {
            ++observed;
        }

        close_owned(next);
    }

    char facts[160];
    snprintf(facts, sizeof(facts),
             "{\"attempts\":1024,\"equal_value_observations\":%u,"
             "\"reuse_is_required\":false}",
             observed);
    result("IO-R06", "handle-reuse-observation", 1, facts);
}

static void pipes_and_events(void) {
    HANDLE reader;
    HANDLE writer;
    require(CreatePipe(&reader, &writer, NULL, 0), "CreatePipe");
    HANDLE copy = duplicate(writer, 0, DUPLICATE_SAME_ACCESS);
    close_owned(writer);
    DWORD available = 1;
    BOOL before = PeekNamedPipe(reader, NULL, 0, NULL, &available, NULL);
    close_owned(copy);
    char byte = 0;
    DWORD count = 0;
    BOOL after = ReadFile(reader, &byte, 1, &count, NULL);
    DWORD error = GetLastError();
    result("IO-R08", "pipe-final-writer-eof",
           before && available == 0 && !after && error == ERROR_BROKEN_PIPE,
           "{\"before_final_close\":\"connected-empty\",\"after_error\":109}");
    close_owned(reader);

    HANDLE event = CreateEventW(NULL, TRUE, FALSE, NULL);
    require(event != NULL, "CreateEventW");
    HANDLE event_copy = duplicate(event, 0, DUPLICATE_SAME_ACCESS);
    close_owned(event);
    require(SetEvent(event_copy), "SetEvent duplicate");
    result("IO-R10", "event-after-original-close",
           WaitForSingleObject(event_copy, 0) == WAIT_OBJECT_0, "{\"duplicate_signaled\":true}");
    close_owned(event_copy);
}

static void crt_ownership(void) {
    HANDLE original = open_file(L"stream.bin", CREATE_NEW);
    int descriptor = _open_osfhandle((intptr_t)original, _O_RDWR | _O_BINARY);
    require(descriptor >= 0, "_open_osfhandle ownership transfer");
    intptr_t borrowed = _get_osfhandle(descriptor);
    int copied = _dup(descriptor);
    require(copied >= 0, "_dup");
    HANDLE copied_handle = (HANDLE)_get_osfhandle(copied);
    require(copied_handle != INVALID_HANDLE_VALUE, "_get_osfhandle duplicated descriptor");
    FILE *stream = _fdopen(descriptor, "w+b");
    require(stream != NULL, "_fdopen");
    require(fputc('X', stream) == 'X' && fclose(stream) == 0, "fclose owns original handle");
    DWORD flags = 0;
    BOOL original_valid = GetHandleInformation(original, &flags);
    DWORD original_error = GetLastError();
    require(_lseek(copied, 0, SEEK_SET) == 0, "rewind duplicated CRT descriptor");
    char byte = 0;
    require(_read(copied, &byte, 1) == 1, "read duplicated CRT descriptor");
    require(_close(copied) == 0, "_close copied descriptor");
    BOOL copy_valid = GetHandleInformation(copied_handle, &flags);
    DWORD copy_error = GetLastError();
    result("IO-R11", "ucrt-handle-transfer",
           (HANDLE)borrowed == original && !original_valid &&
               original_error == ERROR_INVALID_HANDLE && byte == 'X' && !copy_valid &&
               copy_error == ERROR_INVALID_HANDLE,
           "{\"get_osfhandle_borrowed_same_handle\":true,\"fclose_closed_original\":true,"
           "\"dup_survived\":true,\"close_closed_duplicate\":true}");
    require(DeleteFileW(L"stream.bin"), "delete stream file");
}

static void child_retirement(void) {
    HANDLE file = CreateFileW(L"retired.bin", GENERIC_READ | GENERIC_WRITE, 0, NULL, CREATE_NEW,
                              FILE_ATTRIBUTE_NORMAL, NULL);
    DWORD count = 0;

    if (file == INVALID_HANDLE_VALUE || !WriteFile(file, "X", 1, &count, NULL) || count != 1) {
        ExitProcess(41);
    }

    /* No explicit CloseHandle: normal OS process retirement releases the exclusive open. */
    ExitProcess(37);
}

static void termination(void) {
    wchar_t executable[MAX_PATH];
    DWORD length = GetModuleFileNameW(NULL, executable, MAX_PATH);
    require(length > 0 && length < MAX_PATH, "current executable path");
    wchar_t command[MAX_PATH + 40];
    require(swprintf(command, MAX_PATH + 40, L"\"%ls\" --child-retirement", executable) > 0,
            "child command");
    STARTUPINFOW startup;
    PROCESS_INFORMATION process;
    ZeroMemory(&startup, sizeof(startup));
    ZeroMemory(&process, sizeof(process));
    startup.cb = (DWORD)sizeof(startup);
    require(CreateProcessW(NULL, command, NULL, NULL, FALSE, 0, NULL, NULL, &startup, &process),
            "CreateProcessW retirement child");
    DWORD waited = WaitForSingleObject(process.hProcess, 5000);

    if (waited != WAIT_OBJECT_0) {
        TerminateProcess(process.hProcess, 42);
        WaitForSingleObject(process.hProcess, 5000);
    }

    require(waited == WAIT_OBJECT_0, "bounded child termination");
    DWORD code = 0;
    require(GetExitCodeProcess(process.hProcess, &code), "child exit code");
    close_owned(process.hThread);
    close_owned(process.hProcess);
    HANDLE reopened = open_file(L"retired.bin", OPEN_EXISTING);
    result(
        "IO-R12", "native-process-retirement", code == 37 && read_byte(reopened) == 'X',
        "{\"child_exit\":37,\"exclusive_open_released\":true,\"committed_write_survived\":true}");
    close_owned(reopened);
    require(DeleteFileW(L"retired.bin"), "delete retired child file");
}

static void socket_closure(void) {
    WSADATA startup;
    require(WSAStartup(MAKEWORD(2, 2), &startup) == 0, "WSAStartup");
    SOCKET endpoint = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    require(endpoint != INVALID_SOCKET, "socket");
    require(closesocket(endpoint) == 0, "closesocket");
    int type = 0;
    int length = (int)sizeof(type);
    int query = getsockopt(endpoint, SOL_SOCKET, SO_TYPE, (char *)&type, &length);
    int error = WSAGetLastError();
    char facts[256];
    /* A closed SOCKET value can be reused immediately; this query is observational. */
    snprintf(facts, sizeof(facts),
             "{\"closesocket_succeeded\":true,\"query_return\":%d,"
             "\"query_error_if_failed\":%d,\"query_type_if_succeeded\":%d,"
             "\"numeric_reuse_outcome_required\":false}",
             query, query == SOCKET_ERROR ? error : 0, query == 0 ? type : 0);
    result("IO-R13", "winsock-specific-close", 1, facts);
    require(WSACleanup() == 0, "WSACleanup");
}

static void failed_duplication(void) {
    HANDLE source = CreateEventW(NULL, TRUE, FALSE, NULL);
    require(source != NULL, "create rollback source");
    HANDLE target = NULL;
    BOOL duplicated = DuplicateHandle(GetCurrentProcess(), source, NULL, &target, 0, FALSE,
                                      DUPLICATE_SAME_ACCESS);
    DWORD duplicate_error = GetLastError();
    BOOL source_valid = SetEvent(source);
    char facts[160];
    snprintf(facts, sizeof(facts),
             "{\"duplication_error\":%lu,\"source_valid\":%s,"
             "\"close_source_flag\":false}",
             duplicate_error, source_valid ? "true" : "false");
    result("IO-R14", "failed-duplication-preserves-source", !duplicated && source_valid, facts);
    close_owned(source);
}

static void record_runtime(void) {
    HMODULE runtime = GetModuleHandleW(L"ucrtbase.dll");
    require(runtime != NULL, "dynamically linked UCRT loaded");
    wchar_t path[32768];
    DWORD count = GetModuleFileNameW(runtime, path, 32768);
    require(count > 0 && count < 32768, "loaded UCRT path");
    FILE *output = _wfopen(L"runtime-module.txt", L"wb");
    require(output != NULL, "runtime identity sidecar");
    require(fwrite(path, sizeof(wchar_t), count, output) == count && fclose(output) == 0,
            "write runtime identity sidecar");
}

int wmain(int argc, wchar_t **argv) {
    require(sizeof(void *) == 8, "x64 Windows fixture");

    if (argc == 2 && wcscmp(argv[1], L"--child-retirement") == 0) {
        child_retirement();
    }

    record_runtime();
    files();
    reuse();
    pipes_and_events();
    crt_ownership();
    termination();
    socket_closure();
    failed_duplication();
    return 0;
}
