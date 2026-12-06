/* Original RTP.2a research harness. Upstream source remains a separate input.
 * Host-owned mappings only: none of these pointers are Forge guest addresses. */
#define _GNU_SOURCE 1
#include <dlfcn.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

int rtp_musl_strcmp(const char *, const char *);
typedef int (*comparator)(const char *, const char *);
static comparator host_compare;
static const int sentinel = 12345;

static int sign_of(int value) {
    return (value > 0) - (value < 0);
}

int rtp_initialize(void) {
    void *symbol = dlsym(RTLD_DEFAULT, "strcmp");
    if (!symbol || sizeof(symbol) != sizeof(host_compare)) {
        return 1;
    }
    memcpy(&host_compare, &symbol, sizeof(symbol));
    return 0;
}

const char *rtp_host_image(void) {
    Dl_info info;
    void *symbol = NULL;
    memcpy(&symbol, &host_compare, sizeof(symbol));
    return dladdr(symbol, &info) ? info.dli_fname : "unresolved";
}

/* Deliberately invalid substitution for the guest incremental-access contract.
 * Volatile accesses make both complete scans observable; the fixture is never
 * linked into production. It is only called with host buffers/isolated guards. */
static int staged_compare(const char *left, const char *right) {
    const volatile unsigned char *a = (const volatile unsigned char *)left;
    const volatile unsigned char *b = (const volatile unsigned char *)right;
    size_t left_length = 0;
    size_t right_length = 0;
    while (a[left_length]) {
        ++left_length;
    }
    while (b[right_length]) {
        ++right_length;
    }
    char *left_copy = malloc(left_length + 1);
    char *right_copy = malloc(right_length + 1);
    if (!left_copy || !right_copy) {
        free(left_copy);
        free(right_copy);
        _exit(71);
    }
    memcpy(left_copy, left, left_length + 1);
    memcpy(right_copy, right, right_length + 1);
    int result = sign_of(rtp_musl_strcmp(left_copy, right_copy));
    free(left_copy);
    free(right_copy);
    return result;
}

int rtp_call(int variant, const char *left, const char *right, int *after) {
    int result;
    errno = sentinel;
    switch (variant) {
    case 0:
        result = rtp_musl_strcmp(left, right);
        break;
    case 1:
        result = sign_of(rtp_musl_strcmp(left, right));
        break;
    case 2:
        result = host_compare(left, right);
        break;
    case 3:
        result = sign_of(host_compare(left, right));
        break;
    case 4:
        result = staged_compare(left, right);
        break;
    default:
        _exit(72);
    }
    *after = errno;
    return result;
}

#ifdef RTP_EXECUTABLE
static const char *names[] = {"musl_raw", "musl_normalized", "host_raw",
                              "host_normalized", "staged_normalized"};

struct Mapping {
    char *base;
    char *begin;
    char *end;
    size_t page;
};

static struct Mapping mapping(void) {
    long page = sysconf(_SC_PAGESIZE);
    if (page <= 0 || (unsigned long)page > SIZE_MAX / 4) {
        _exit(70);
    }
    char *base = mmap(NULL, (size_t)page * 4, PROT_NONE,
                      MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (base == MAP_FAILED || mprotect(base + page, (size_t)page * 2,
                                      PROT_READ | PROT_WRITE)) {
        _exit(70);
    }
    struct Mapping result = {base, base + page, base + 3 * page, (size_t)page};
    return result;
}

struct Observation {
    int result;
    int error_after;
    int difference;
};

/* Kinds 0..3 are valid C strings. Kinds 4..7 deliberately lack reachable
 * terminators and characterize this implementation's fault/access behavior. */
static struct Observation guarded(int variant, int kind, size_t length,
                                  size_t left_gap, size_t right_gap) {
    struct Mapping a = mapping();
    struct Mapping b = mapping();
    char *left = a.end - left_gap - length - 1;
    char *right = b.end - right_gap - length - 1;
    memset(left, 'A', length);
    memset(right, 'A', length);
    left[length] = right[length] = 0;
    int difference = 0;
    if (kind == 1) {
        left[length - 1] = 'a';
        right[length - 1] = 'z';
        difference = -25;
    } else if (kind == 2) {
        right = left;
    } else if (kind == 3) {
        right = left + 1;
        difference = 'A';
    } else if (kind == 4) {
        left = a.end - 1;
        right = b.end - 1;
        *left = 'a';
        *right = 'z';
        difference = -25;
    } else if (kind == 5) {
        left = a.end - 64;
        right = b.end - 64;
        memset(left, 'x', 64);
        memset(right, 'x', 64);
        *left = 'a';
        *right = 'z';
        difference = -25;
    } else if (kind == 6) {
        left = a.end - 1;
        right = b.end - 2;
        *left = 'A';
        right[0] = right[1] = 'A';
    } else if (kind == 7) {
        left = a.end - 2;
        right = b.end - 1;
        left[0] = left[1] = 'A';
        *right = 'A';
    }
    if (mprotect(a.begin, a.page * 2, PROT_READ) ||
        mprotect(b.begin, b.page * 2, PROT_READ)) {
        _exit(70);
    }
    struct Observation observation;
    observation.difference = difference;
    observation.result = rtp_call(variant, left, right, &observation.error_after);
    if (munmap(a.base, a.page * 4) || munmap(b.base, b.page * 4)) {
        _exit(70);
    }
    return observation;
}

static int guard_case(const char *label, int variant, int kind, size_t length,
                      size_t left_gap, size_t right_gap) {
    int channel[2];
    if (pipe(channel)) {
        return 1;
    }
    fflush(stdout);
    pid_t child = fork();
    if (child < 0) {
        close(channel[0]);
        close(channel[1]);
        return 1;
    }
    if (child == 0) {
        close(channel[0]);
        struct rlimit limit = {0, 0};
        if (setrlimit(RLIMIT_CORE, &limit)) {
            _exit(70);
        }
        struct Observation observation = guarded(variant, kind, length, left_gap, right_gap);
        ssize_t sent = write(channel[1], &observation, sizeof(observation));
        close(channel[1]);
        _exit(sent == (ssize_t)sizeof(observation) ? 0 : 70);
    }
    close(channel[1]);
    struct Observation observation = {0};
    ssize_t received;
    do {
        received = read(channel[0], &observation, sizeof(observation));
    } while (received < 0 && errno == EINTR);
    close(channel[0]);
    int status;
    while (waitpid(child, &status, 0) < 0) {
        if (errno != EINTR) {
            return 1;
        }
    }
    printf("{\"case\":\"%s\",\"variant\":\"%s\",\"input_domain\":\"%s\","
           "\"prefix_length\":%zu,\"left_gap\":%zu,\"right_gap\":%zu,",
           label, names[variant], kind <= 3 ? "valid_c_strings" : "invalid_fault_characterization",
           length, left_gap, right_gap);
    if (WIFSIGNALED(status)) {
        printf("\"outcome\":\"signal\",\"signal\":%d}\n", WTERMSIG(status));
        return 0;
    }
    if (!WIFEXITED(status) || WEXITSTATUS(status) != 0 ||
        received != (ssize_t)sizeof(observation)) {
        fprintf(stderr, "guard harness failed for %s: raw wait status %d\n", label, status);
        return 1;
    }
    printf("\"outcome\":\"returned\",\"result\":%d,\"unsigned_difference\":%d,"
           "\"errno_after\":%d}\n", observation.result,
           observation.difference, observation.error_after);
    return 0;
}

static int guards(void) {
    const size_t left_gaps[] = {0, 1, 7, 31};
    const size_t right_gaps[] = {0, 3, 15, 63};
    const size_t lengths[] = {0, 1, 31, 255, (size_t)sysconf(_SC_PAGESIZE) + 17};
    for (int variant = 0; variant < 5; ++variant) {
        for (size_t n = 0; n < sizeof(lengths) / sizeof(lengths[0]); ++n) {
            for (size_t a = 0; a < 4; ++a) {
                for (size_t b = 0; b < 4; ++b) {
                    if (guard_case("independent_nul_boundary", variant, 0, lengths[n],
                                   left_gaps[a], right_gaps[b])) {
                        return 1;
                    }
                }
            }
        }
        if (guard_case("valid_difference_before_nul", variant, 1, 31, 0, 0) ||
            guard_case("identical_pointer", variant, 2, 31, 0, 0) ||
            guard_case("overlapping_readonly", variant, 3, 31, 0, 0) ||
            guard_case("difference_at_guard", variant, 4, 1, 0, 0) ||
            guard_case("difference_before_later_guard", variant, 5, 64, 0, 0) ||
            guard_case("equal_prefix_left_fault", variant, 6, 1, 0, 0) ||
            guard_case("equal_prefix_right_fault", variant, 7, 1, 0, 0)) {
            return 1;
        }
    }
    return 0;
}

/* Standalone valid-buffer run permits ASan/UBSan instrumentation without
 * injecting a sanitizer runtime into the Python interpreter. */
static int valid_corpus(void) {
    unsigned cases = 0;
    for (int variant = 0; variant < 5; ++variant) {
        unsigned mismatches = 0;
        unsigned errors = 0;
        for (unsigned a = 0; a < 256; ++a) {
            for (unsigned b = 0; b < 256; ++b) {
                char left[2] = {(char)a, 0};
                char right[2] = {(char)b, 0};
                int after = 0;
                int result = rtp_call(variant, left, right, &after);
                int expected = (int)a - (int)b;
                mismatches += variant == 0 ? result != expected :
                               sign_of(result) != sign_of(expected);
                errors += after != sentinel;
            }
        }
        cases = 65536;
        printf("{\"variant\":\"%s\",\"valid_cases\":%u,\"semantic_mismatches\":%u,"
               "\"errno_changes\":%u}\n", names[variant], cases, mismatches, errors);
        if (mismatches || errors) {
            return 1;
        }
    }
    return 0;
}

int main(int argc, char **argv) {
    if (rtp_initialize()) {
        fprintf(stderr, "native strcmp resolution failed\n");
        return 1;
    }
    if (argc == 2 && strcmp(argv[1], "--valid") == 0) {
        return valid_corpus();
    }
    return guards();
}
#endif
