#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0602
#define _CRT_SECURE_NO_WARNINGS

#include <windows.h>

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>

/* Original, standalone native Windows specimen. No Forge runtime is linked. */
enum { watchdog_ms = 5000, no_packet_ms = 25 };

typedef struct Pipe {
    HANDLE reader;
    HANDLE writer;
} Pipe;

typedef struct Read {
    OVERLAPPED overlapped;
    HANDLE event;
    unsigned char byte;
    BOOL submit_ok;
    DWORD submit_error;
} Read;

typedef struct Packet {
    BOOL ok;
    DWORD error;
    DWORD bytes;
    ULONG_PTR key;
    OVERLAPPED *overlapped;
} Packet;

static void require(int condition, const char *message) {
    if (!condition) {
        fprintf(stderr, "fixture precondition/terminal watchdog failed: %s (error=%lu)\n", message,
                GetLastError());
        fflush(stdout);
        /* ExitProcess retains the address space until native I/O is retired. */
        ExitProcess(2);
    }
}

static void close_owned(HANDLE handle) { require(CloseHandle(handle), "CloseHandle"); }

static HANDLE event(int manual) {
    HANDLE value = CreateEventW(NULL, manual, FALSE, NULL);
    require(value != NULL, "CreateEventW");
    return value;
}

static Pipe pipe_pair(void) {
    static unsigned serial = 0;
    wchar_t name[120];
    int length = swprintf(name, sizeof(name) / sizeof(name[0]), L"\\\\.\\pipe\\forge-io1b-%lu-%u",
                          GetCurrentProcessId(), ++serial);
    require(length > 0 && (size_t)length < sizeof(name) / sizeof(name[0]), "pipe name");

    Pipe pipe;
    pipe.reader =
        CreateNamedPipeW(name, PIPE_ACCESS_INBOUND | FILE_FLAG_OVERLAPPED,
                         PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT, 1, 4096, 4096, 0, NULL);
    require(pipe.reader != INVALID_HANDLE_VALUE, "CreateNamedPipeW");
    OVERLAPPED connect = {0};
    connect.hEvent = event(TRUE);
    BOOL connected = ConnectNamedPipe(pipe.reader, &connect);
    DWORD connect_error = GetLastError();
    require(!connected && connect_error == ERROR_IO_PENDING, "controlled pending connect");

    pipe.writer = CreateFileW(name, GENERIC_WRITE, 0, NULL, OPEN_EXISTING, 0, NULL);
    require(pipe.writer != INVALID_HANDLE_VALUE, "CreateFileW pipe writer");
    require(WaitForSingleObject(connect.hEvent, watchdog_ms) == WAIT_OBJECT_0,
            "connect terminal event");
    DWORD count = 0;
    require(GetOverlappedResult(pipe.reader, &connect, &count, FALSE), "connect result");
    close_owned(connect.hEvent);
    return pipe;
}

static void close_pipe(Pipe *pipe) {
    close_owned(pipe->writer);
    close_owned(pipe->reader);
}

static void begin_read(Pipe *pipe, Read *read, int low_event_bit) {
    ZeroMemory(read, sizeof(*read));
    read->event = event(TRUE);
    read->overlapped.hEvent = (HANDLE)((uintptr_t)read->event | (uintptr_t)low_event_bit);
    SetLastError(0);
    read->submit_ok = ReadFile(pipe->reader, &read->byte, 1, NULL, &read->overlapped);
    read->submit_error = GetLastError();
    require(read->submit_ok || read->submit_error == ERROR_IO_PENDING, "read admission");
}

static void require_pending(Read *read) {
    require(!read->submit_ok && read->submit_error == ERROR_IO_PENDING,
            "empty pipe must establish pending read");
    require(WaitForSingleObject(read->event, 0) == WAIT_TIMEOUT, "pending event nonsignaled");
}

static DWORD terminal_event(Read *read) {
    DWORD wait = WaitForSingleObject(read->event, watchdog_ms);
    require(wait == WAIT_OBJECT_0, "read terminal event");
    return wait;
}

static void write_byte(Pipe *pipe, unsigned char byte, BOOL *ok, DWORD *count) {
    *count = 0;
    *ok = WriteFile(pipe->writer, &byte, 1, count, NULL);
    require(*ok && *count == 1, "release one byte");
}

static HANDLE completion_port(HANDLE reader) {
    HANDLE port = CreateIoCompletionPort(reader, NULL, (ULONG_PTR)0x1234, 1);
    require(port != NULL, "CreateIoCompletionPort");
    return port;
}

static Packet dequeue(HANDLE port, DWORD milliseconds) {
    Packet packet = {0};
    SetLastError(0);
    packet.ok = GetQueuedCompletionStatus(port, &packet.bytes, &packet.key, &packet.overlapped,
                                          milliseconds);
    packet.error = GetLastError();
    return packet;
}

static void synchronous(void) {
    HANDLE reader;
    HANDLE writer;
    require(CreatePipe(&reader, &writer, NULL, 0), "CreatePipe synchronous");
    unsigned char source = 'A';
    unsigned char destination = 0;
    DWORD wrote = 0;
    DWORD received = 0;
    BOOL write_ok = WriteFile(writer, &source, 1, &wrote, NULL);
    require(write_ok && wrote == 1, "seed synchronous pipe");
    BOOL read_ok = ReadFile(reader, &destination, 1, &received, NULL);
    printf("{\"id\":\"IO-O01\",\"facts\":{\"write_ok\":%d,\"write_bytes\":%lu,"
           "\"read_ok\":%d,\"read_bytes\":%lu,\"byte\":%u}}\n",
           write_ok, wrote, read_ok, received, (unsigned)destination);
    close_owned(writer);
    close_owned(reader);
}

static void pending(void) {
    Pipe pipe = pipe_pair();
    Read read;
    begin_read(&pipe, &read, FALSE);
    require_pending(&read);
    DWORD event_before = WaitForSingleObject(read.event, 0);
    DWORD count = 0;
    SetLastError(0);
    BOOL query = GetOverlappedResult(pipe.reader, &read.overlapped, &count, FALSE);
    DWORD query_error = GetLastError();
    SetLastError(0);
    BOOL query_ex = GetOverlappedResultEx(pipe.reader, &read.overlapped, &count, 0, FALSE);
    DWORD query_ex_error = GetLastError();
    SetLastError(0);
    BOOL timed = GetOverlappedResultEx(pipe.reader, &read.overlapped, &count, 1, FALSE);
    DWORD timed_error = GetLastError();
    ULONG_PTR pending_status = read.overlapped.Internal;
    BOOL cancel = CancelIoEx(pipe.reader, &read.overlapped);
    require(cancel, "cancel pending-only specimen");
    DWORD waited = terminal_event(&read);
    SetLastError(0);
    BOOL result = GetOverlappedResult(pipe.reader, &read.overlapped, &count, FALSE);
    DWORD result_error = GetLastError();
    printf("{\"id\":\"IO-O02\",\"facts\":{\"submit_ok\":%d,\"submit_error\":%lu,"
           "\"event_before\":%lu,\"query_ok\":%d,\"query_error\":%lu,\"query_ex_ok\":%d,"
           "\"query_ex_error\":%lu,\"timed_ok\":%d,\"timed_error\":%lu,"
           "\"pending_status\":%llu,\"cancel_ok\":%d,\"terminal_wait\":%lu,"
           "\"terminal_ok\":%d,\"terminal_error\":%lu}}\n",
           read.submit_ok, read.submit_error, event_before, query, query_error, query_ex,
           query_ex_error, timed, timed_error, (unsigned long long)pending_status, cancel, waited,
           result, result_error);
    close_owned(read.event);
    close_pipe(&pipe);
}

static void successful_pending(void) {
    Pipe pipe = pipe_pair();
    Read read;
    begin_read(&pipe, &read, FALSE);
    require_pending(&read);
    BOOL wrote = FALSE;
    DWORD write_count = 0;
    write_byte(&pipe, 'S', &wrote, &write_count);
    DWORD waited = terminal_event(&read);
    DWORD count = 0;
    BOOL result = GetOverlappedResult(pipe.reader, &read.overlapped, &count, FALSE);
    printf("{\"id\":\"IO-O03\",\"facts\":{\"submit_ok\":%d,\"submit_error\":%lu,"
           "\"write_ok\":%d,\"write_bytes\":%lu,\"terminal_wait\":%lu,"
           "\"terminal_ok\":%d,\"bytes\":%lu,\"byte\":%u,\"internal\":%llu,"
           "\"internal_high\":%llu}}\n",
           read.submit_ok, read.submit_error, wrote, write_count, waited, result, count,
           (unsigned)read.byte, (unsigned long long)read.overlapped.Internal,
           (unsigned long long)read.overlapped.InternalHigh);
    close_owned(read.event);
    close_pipe(&pipe);
}

static void cancelled(void) {
    Pipe pipe = pipe_pair();
    Read read;
    begin_read(&pipe, &read, FALSE);
    require_pending(&read);
    SetLastError(0);
    BOOL cancel = CancelIoEx(pipe.reader, &read.overlapped);
    DWORD cancel_error = GetLastError();
    require(cancel, "controlled cancellation accepted");
    DWORD waited = terminal_event(&read);
    DWORD count = 0;
    SetLastError(0);
    BOOL result = GetOverlappedResult(pipe.reader, &read.overlapped, &count, FALSE);
    DWORD result_error = GetLastError();
    SetLastError(0);
    BOOL late_cancel = CancelIoEx(pipe.reader, &read.overlapped);
    DWORD late_error = GetLastError();
    printf("{\"id\":\"IO-O04\",\"facts\":{\"submit_ok\":%d,\"submit_error\":%lu,"
           "\"cancel_ok\":%d,\"cancel_error\":%lu,\"terminal_wait\":%lu,"
           "\"terminal_ok\":%d,\"terminal_error\":%lu,\"late_cancel_ok\":%d,"
           "\"late_cancel_error\":%lu}}\n",
           read.submit_ok, read.submit_error, cancel, cancel_error, waited, result, result_error,
           late_cancel, late_error);
    close_owned(read.event);
    close_pipe(&pipe);
}

typedef struct Writer {
    Pipe *pipe;
    HANDLE ready;
    HANDLE gate;
    BOOL ok;
    DWORD count;
} Writer;

static DWORD WINAPI racing_writer(void *argument) {
    Writer *writer = (Writer *)argument;
    require(SetEvent(writer->ready), "writer ready");
    require(WaitForSingleObject(writer->gate, watchdog_ms) == WAIT_OBJECT_0, "writer gate");
    write_byte(writer->pipe, 'R', &writer->ok, &writer->count);
    return 0;
}

static void cancellation_race(void) {
    Pipe pipe = pipe_pair();
    Read read;
    begin_read(&pipe, &read, FALSE);
    require_pending(&read);
    Writer writer = {&pipe, event(TRUE), event(TRUE), FALSE, 0};
    HANDLE thread = CreateThread(NULL, 0, racing_writer, &writer, 0, NULL);
    require(thread != NULL, "CreateThread race writer");
    require(WaitForSingleObject(writer.ready, watchdog_ms) == WAIT_OBJECT_0, "writer ready wait");
    require(SetEvent(writer.gate), "release race gate");
    SetLastError(0);
    BOOL cancel = CancelIoEx(pipe.reader, &read.overlapped);
    DWORD cancel_error = GetLastError();
    DWORD joined = WaitForSingleObject(thread, watchdog_ms);
    require(joined == WAIT_OBJECT_0, "join writer before releasing context");
    DWORD waited = terminal_event(&read);
    DWORD count = 0;
    SetLastError(0);
    BOOL result = GetOverlappedResult(pipe.reader, &read.overlapped, &count, FALSE);
    DWORD result_error = GetLastError();
    /* The canceled destination is not inspected as a successful transfer. */
    int byte = result ? (int)read.byte : -1;
    printf("{\"id\":\"IO-O05\",\"facts\":{\"submit_ok\":%d,\"submit_error\":%lu,"
           "\"cancel_ok\":%d,\"cancel_error\":%lu,\"writer_join\":%lu,\"write_ok\":%d,"
           "\"write_bytes\":%lu,\"terminal_wait\":%lu,\"terminal_ok\":%d,"
           "\"terminal_error\":%lu,\"bytes\":%lu,\"byte\":%d}}\n",
           read.submit_ok, read.submit_error, cancel, cancel_error, joined, writer.ok, writer.count,
           waited, result, result_error, count, byte);
    close_owned(thread);
    close_owned(writer.gate);
    close_owned(writer.ready);
    close_owned(read.event);
    close_pipe(&pipe);
}

static void close_outstanding(void) {
    Pipe pipe = pipe_pair();
    HANDLE port = completion_port(pipe.reader);
    Read read;
    begin_read(&pipe, &read, FALSE);
    require_pending(&read);
    BOOL closed = CloseHandle(pipe.reader);
    require(closed, "close last server handle with pending read");
    Packet packet = dequeue(port, watchdog_ms);
    require(packet.overlapped == &read.overlapped, "closed-handle terminal packet");
    DWORD waited = terminal_event(&read);
    printf("{\"id\":\"IO-O06\",\"facts\":{\"submit_ok\":%d,\"submit_error\":%lu,"
           "\"close_ok\":%d,\"packet_ok\":%d,\"packet_error\":%lu,"
           "\"packet_key\":%llu,\"same_overlapped\":%d,\"terminal_wait\":%lu}}\n",
           read.submit_ok, read.submit_error, closed, packet.ok, packet.error,
           (unsigned long long)packet.key, packet.overlapped == &read.overlapped, waited);
    close_owned(read.event);
    close_owned(pipe.writer);
    close_owned(port);
}

static void events(void) {
    Pipe pipe = pipe_pair();
    Read read;
    begin_read(&pipe, &read, FALSE);
    require_pending(&read);
    HANDLE copy = NULL;
    require(DuplicateHandle(GetCurrentProcess(), read.event, GetCurrentProcess(), &copy, 0, FALSE,
                            DUPLICATE_SAME_ACCESS),
            "duplicate completion event");
    DWORD before = WaitForSingleObject(copy, 0);
    BOOL wrote = FALSE;
    DWORD write_count = 0;
    write_byte(&pipe, 'E', &wrote, &write_count);
    DWORD copy_wait = WaitForSingleObject(copy, watchdog_ms);
    require(copy_wait == WAIT_OBJECT_0, "duplicate event terminal");
    DWORD original_wait = WaitForSingleObject(read.event, 0);
    DWORD count = 0;
    BOOL result = GetOverlappedResult(pipe.reader, &read.overlapped, &count, FALSE);
    ULONG_PTR status = read.overlapped.Internal;
    ULONG_PTR transferred = read.overlapped.InternalHigh;
    require(ResetEvent(copy), "reset shared manual event");
    DWORD reset_wait = WaitForSingleObject(read.event, 0);

    HANDLE automatic = event(FALSE);
    HANDLE automatic_copy = NULL;
    require(DuplicateHandle(GetCurrentProcess(), automatic, GetCurrentProcess(), &automatic_copy, 0,
                            FALSE, DUPLICATE_SAME_ACCESS),
            "duplicate auto-reset event");
    require(SetEvent(automatic_copy), "set auto-reset event through duplicate");
    DWORD automatic_first = WaitForSingleObject(automatic, 0);
    DWORD automatic_second = WaitForSingleObject(automatic_copy, 0);
    printf("{\"id\":\"IO-O07\",\"facts\":{\"submit_ok\":%d,\"submit_error\":%lu,"
           "\"duplicate_before\":%lu,\"write_ok\":%d,\"write_bytes\":%lu,"
           "\"duplicate_wait\":%lu,\"original_wait\":%lu,\"terminal_ok\":%d,"
           "\"bytes\":%lu,\"byte\":%u,\"internal\":%llu,\"internal_high\":%llu,"
           "\"reset_wait\":%lu,\"auto_first\":%lu,\"auto_second\":%lu}}\n",
           read.submit_ok, read.submit_error, before, wrote, write_count, copy_wait, original_wait,
           result, count, (unsigned)read.byte, (unsigned long long)status,
           (unsigned long long)transferred, reset_wait, automatic_first, automatic_second);
    close_owned(automatic_copy);
    close_owned(automatic);
    close_owned(copy);
    close_owned(read.event);
    close_pipe(&pipe);
}

static void port_case(const char *name, int preseed, int skip_success, int low_bit) {
    Pipe pipe = pipe_pair();
    HANDLE port = completion_port(pipe.reader);
    BOOL set_mode = TRUE;

    if (skip_success) {
        set_mode =
            SetFileCompletionNotificationModes(pipe.reader, FILE_SKIP_COMPLETION_PORT_ON_SUCCESS);
        require(set_mode, "set completion suppression mode");
    }

    BOOL wrote = FALSE;
    DWORD write_count = 0;

    if (preseed) {
        write_byte(&pipe, 'P', &wrote, &write_count);
    }

    Read read;
    begin_read(&pipe, &read, low_bit);

    if (preseed) {
        require(read.submit_ok, "preseeded pipe must qualify immediate completion");
    } else {
        require_pending(&read);
        write_byte(&pipe, 'P', &wrote, &write_count);
    }

    int suppressed = low_bit || (skip_success && read.submit_ok);
    DWORD waited = terminal_event(&read);
    Packet packet = dequeue(port, suppressed ? no_packet_ms : watchdog_ms);

    if (!suppressed) {
        require(packet.overlapped == &read.overlapped, "expected completion packet");
    }

    Packet after = dequeue(port, 0);
    printf("\"%s\":{\"submit_ok\":%d,\"submit_error\":%lu,\"write_ok\":%d,"
           "\"write_bytes\":%lu,\"terminal_wait\":%lu,\"packet_ok\":%d,"
           "\"packet_error\":%lu,\"packet_bytes\":%lu,\"packet_key\":%llu,"
           "\"packet_null\":%d,\"same_overlapped\":%d,\"byte\":%u,"
           "\"next_ok\":%d,\"next_error\":%lu,\"next_null\":%d}",
           name, read.submit_ok, read.submit_error, wrote, write_count, waited, packet.ok,
           packet.error, packet.bytes, (unsigned long long)packet.key, packet.overlapped == NULL,
           packet.overlapped == &read.overlapped, (unsigned)read.byte, after.ok, after.error,
           after.overlapped == NULL);
    close_owned(read.event);
    close_pipe(&pipe);
    close_owned(port);
}

static void ports(void) {
    printf("{\"id\":\"IO-O08\",\"facts\":{");
    port_case("pending", FALSE, FALSE, FALSE);
    printf(",");
    port_case("immediate", TRUE, FALSE, FALSE);
    printf(",");
    port_case("skip_immediate", TRUE, TRUE, FALSE);
    printf(",");
    port_case("skip_pending", FALSE, TRUE, FALSE);
    printf(",");
    port_case("low_bit_pending", FALSE, FALSE, TRUE);
    printf("}}\n");
}

static void rejected_submission(void) {
    Pipe pipe = pipe_pair();
    HANDLE port = completion_port(pipe.reader);
    OVERLAPPED overlapped = {0};
    overlapped.hEvent = event(TRUE);
    unsigned char source = 'X';
    SetLastError(0);
    BOOL submitted = WriteFile(pipe.reader, &source, 1, NULL, &overlapped);
    DWORD submission_error = GetLastError();
    require(!submitted && submission_error != ERROR_IO_PENDING,
            "read-only server rejects write before admission");
    Packet packet = dequeue(port, no_packet_ms);
    printf("{\"id\":\"IO-O09\",\"facts\":{\"submit_ok\":%d,\"submit_error\":%lu,"
           "\"packet_ok\":%d,\"packet_error\":%lu,\"packet_null\":%d}}\n",
           submitted, submission_error, packet.ok, packet.error, packet.overlapped == NULL);
    close_owned(overlapped.hEvent);
    close_pipe(&pipe);
    close_owned(port);
}

int main(void) {
    require(sizeof(void *) == 8, "native x64 pointer width");
    synchronous();
    pending();
    successful_pending();
    cancelled();
    cancellation_race();
    close_outstanding();
    events();
    ports();
    rejected_submission();
    return 0;
}
