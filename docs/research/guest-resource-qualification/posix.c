#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

/* Original, standalone research fixture. It does not link Forge. */
static void require(int condition, const char *operation) {
    if (!condition) {
        fprintf(stderr, "precondition failed: %s (errno=%d)\n", operation, errno);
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

static void close_owned(int descriptor) {
    /* No retry: an interrupted close has platform-specific ownership semantics. */
    require(close(descriptor) == 0, "close owned descriptor");
}

static void files(void) {
    int original = open("file.bin", O_CREAT | O_EXCL | O_RDWR, 0600);
    require(original >= 0, "create file");
    require(write(original, "abcd", 4) == 4, "write file");
    require(lseek(original, 0, SEEK_SET) == 0, "rewind file");
    int duplicate = dup(original);
    require(duplicate >= 0, "duplicate file");
    char first = 0;
    char second = 0;
    require(read(original, &first, 1) == 1, "read original");
    require(read(duplicate, &second, 1) == 1, "read duplicate");
    result("IO-R01", "duplicate-position", first == 'a' && second == 'b',
           "{\"original_byte\":97,\"duplicate_byte\":98}");

    int independent = open("file.bin", O_RDONLY);
    require(independent >= 0, "independent open");
    struct stat first_stat;
    struct stat second_stat;
    require(fstat(original, &first_stat) == 0 && fstat(independent, &second_stat) == 0,
            "file identities");
    char initial = 0;
    require(read(independent, &initial, 1) == 1, "independent read");
    result("IO-R02", "independent-open",
           initial == 'a' && lseek(original, 0, SEEK_CUR) == 2 &&
               first_stat.st_dev == second_stat.st_dev && first_stat.st_ino == second_stat.st_ino,
           "{\"same_filesystem_object\":true,\"independent_position\":1,\"shared_position\":2}");
    close_owned(independent);
    close_owned(original);

    char third = 0;
    require(read(duplicate, &third, 1) == 1, "read after original close");
    result("IO-R03", "close-one-reference", third == 'c', "{\"remaining_byte\":99}");

    void *view = mmap(NULL, 4, PROT_READ, MAP_PRIVATE, duplicate, 0);
    require(view != MAP_FAILED, "map file");
    close_owned(duplicate);
    result("IO-R07", "mapping-after-close", memcmp(view, "abcd", 4) == 0,
           "{\"readable_after_last_file_descriptor_close\":true}");
    require(munmap(view, 4) == 0, "unmap file");
    require(unlink("file.bin") == 0, "unlink file");
}

static void reuse(void) {
    int first = open("first.bin", O_CREAT | O_EXCL | O_RDWR, 0600);
    int second = open("second.bin", O_CREAT | O_EXCL | O_RDWR, 0600);
    require(first >= 0 && second >= 0, "create reuse files");
    require(write(first, "A", 1) == 1 && write(second, "B", 1) == 1, "seed reuse files");
    require(lseek(first, 0, SEEK_SET) == 0 && lseek(second, 0, SEEK_SET) == 0, "rewind reuse");
    int retained = dup(first);
    require(retained >= 0, "retain first open description");
    require(dup2(second, first) == first, "force descriptor number replacement");
    char replacement = 0;
    char old = 0;
    require(read(first, &replacement, 1) == 1 && read(retained, &old, 1) == 1, "read identities");
    result("IO-R06", "native-number-replacement", replacement == 'B' && old == 'A',
           "{\"replacement_byte\":66,\"retained_byte\":65,\"forced_by_dup2\":true}");
    close_owned(first);
    close_owned(second);
    close_owned(retained);
    require(unlink("first.bin") == 0 && unlink("second.bin") == 0, "unlink reuse files");
}

static void pipes(void) {
    int endpoints[2];
    require(pipe(endpoints) == 0, "create pipe");
    int duplicate = dup(endpoints[1]);
    require(duplicate >= 0, "duplicate pipe writer");
    require(fcntl(endpoints[0], F_SETFL, O_NONBLOCK) == 0, "nonblocking pipe reader");
    close_owned(endpoints[1]);
    char byte = 0;
    errno = 0;
    ssize_t before = read(endpoints[0], &byte, 1);
    int before_error = errno;
    close_owned(duplicate);
    ssize_t after = read(endpoints[0], &byte, 1);
    result("IO-R08", "pipe-final-writer-eof",
           before == -1 && (before_error == EAGAIN || before_error == EWOULDBLOCK) && after == 0,
           "{\"before_final_close\":\"would-block\",\"after_final_close\":\"eof\"}");
    close_owned(endpoints[0]);

    require(pipe(endpoints) == 0, "create flags pipe");
    int reader = dup(endpoints[0]);
    require(reader >= 0, "duplicate reader");
    int status = fcntl(reader, F_GETFL);
    require(status >= 0 && fcntl(reader, F_SETFL, status | O_NONBLOCK) == 0, "set shared status");
    require(fcntl(reader, F_SETFD, FD_CLOEXEC) == 0, "set local descriptor flag");
    int original_status = fcntl(endpoints[0], F_GETFL);
    int original_flags = fcntl(endpoints[0], F_GETFD);
    int duplicate_flags = fcntl(reader, F_GETFD);
    require(original_status >= 0 && original_flags >= 0 && duplicate_flags >= 0, "get flags");
    result("IO-R09", "shared-status-local-descriptor-flags",
           (original_status & O_NONBLOCK) != 0 && (original_flags & FD_CLOEXEC) == 0 &&
               (duplicate_flags & FD_CLOEXEC) != 0,
           "{\"nonblocking_shared\":true,\"close_on_exec_shared\":false}");
    close_owned(reader);
    close_owned(endpoints[0]);
    close_owned(endpoints[1]);
}

static void streams(void) {
    int descriptor = open("stream.bin", O_CREAT | O_EXCL | O_RDWR, 0600);
    require(descriptor >= 0, "create stream file");
    int duplicate = dup(descriptor);
    require(duplicate >= 0, "duplicate stream file");
    FILE *stream = fdopen(descriptor, "w+");
    require(stream != NULL, "fdopen transfers descriptor to stream");
    require(fputs("X", stream) >= 0 && fclose(stream) == 0, "fclose flushes and closes descriptor");
    errno = 0;
    int closed = fcntl(descriptor, F_GETFD);
    int closed_error = errno;
    require(lseek(duplicate, 0, SEEK_SET) == 0, "rewind duplicated stream");
    char byte = 0;
    require(read(duplicate, &byte, 1) == 1, "read duplicated stream");
    result("IO-R11", "posix-fdopen-ownership", closed == -1 && closed_error == EBADF && byte == 'X',
           "{\"fclose_closed_supplied_descriptor\":true,\"duplicate_survived\":true}");
    close_owned(duplicate);
    require(unlink("stream.bin") == 0, "unlink stream file");
}

static void termination(void) {
    pid_t child = fork();
    require(child >= 0, "fork retirement child");

    if (child == 0) {
        int descriptor = open("retired.bin", O_CREAT | O_EXCL | O_RDWR, 0600);

        if (descriptor < 0 || write(descriptor, "X", 1) != 1) {
            _exit(41);
        }

        /* Deliberately omit close: OS process retirement owns that cleanup. */
        _exit(37);
    }

    int status = 0;
    require(waitpid(child, &status, 0) == child, "reap retirement child");
    int descriptor = open("retired.bin", O_RDONLY);
    require(descriptor >= 0, "reopen retired child file");
    char byte = 0;
    require(read(descriptor, &byte, 1) == 1, "read committed child effect");
    result("IO-R12", "native-process-retirement",
           WIFEXITED(status) && WEXITSTATUS(status) == 37 && byte == 'X',
           "{\"child_exit\":37,\"committed_write_survived\":true}");
    close_owned(descriptor);
    require(unlink("retired.bin") == 0, "unlink retired child file");
}

static void sockets(void) {
    int pair[2];
    require(socketpair(AF_UNIX, SOCK_STREAM, 0, pair) == 0, "create socket pair");
    int duplicate = dup(pair[0]);
    require(duplicate >= 0, "duplicate socket descriptor");
    close_owned(pair[0]);
    require(send(pair[1], "S", 1, 0) == 1, "send socket byte");
    char byte = 0;
    require(recv(duplicate, &byte, 1, 0) == 1, "receive through duplicate");
    close_owned(duplicate);
    ssize_t eof = recv(pair[1], &byte, 1, 0);
    result("IO-R13", "native-socket-final-close", byte == 'S' && eof == 0,
           "{\"duplicate_survived_close\":true,\"last_close_delivered_eof\":true}");
    close_owned(pair[1]);
}

static void exhaustion(void) {
    struct rlimit previous;
    require(getrlimit(RLIMIT_NOFILE, &previous) == 0, "get descriptor limit");
    struct rlimit limited = previous;

    if (limited.rlim_cur > 64) {
        limited.rlim_cur = 64;
    }

    require(setrlimit(RLIMIT_NOFILE, &limited) == 0, "lower descriptor limit");
    int owned[64];
    size_t count = 0;
    int failure = 0;

    while (count < sizeof(owned) / sizeof(owned[0])) {
        int descriptor = open("/dev/null", O_RDONLY);

        if (descriptor < 0) {
            failure = errno;
            break;
        }

        owned[count++] = descriptor;
    }

    for (size_t index = 0; index < count; ++index) {
        close_owned(owned[index]);
    }

    require(setrlimit(RLIMIT_NOFILE, &previous) == 0, "restore descriptor limit");
    int retry = open("/dev/null", O_RDONLY);
    require(retry >= 0, "acquire after rollback");
    int staged = dup(retry);
    require(staged >= 0, "stage unpublished duplicate");
    close_owned(staged);
    errno = 0;
    int retired = fcntl(staged, F_GETFD);
    int retired_error = errno;
    result(
        "IO-R14", "native-limit-and-rollback",
        failure == EMFILE && count > 0 && retired == -1 && retired_error == EBADF &&
            fcntl(retry, F_GETFD) >= 0,
        "{\"limit_failure\":\"EMFILE\",\"retry_succeeded\":true,\"staged_duplicate_closed\":true}");
    close_owned(retry);
}

int main(void) {
    require(sizeof(void *) == 8, "64-bit native fixture");
    files();
    reuse();
    pipes();
    streams();
    termination();
    sockets();
    exhaustion();
    return 0;
}
