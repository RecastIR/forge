/* SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
 * Native execution of the exact nonterminal reference-fixture.c case body.
 * Reuse the host-owned allocator/lock ledger; no Windows error state is modeled.
 */
#define main rtp2b_ownership_fixture_main
#include "native-harness.c"
#undef main

#define LIMIT 512

typedef int (*table_fn)(_onexit_table_t *);
typedef int (*register_fn)(_onexit_table_t *, _onexit_t);
static table_fn initialize_table = _initialize_onexit_table;
static register_fn register_function = _register_onexit_function;
static table_fn execute_table = _execute_onexit_table;
static _onexit_table_t first_table = {0}, second_table = {0};
static unsigned call_count, event_count;

static void ExitProcess(unsigned code) {
    /* Only failure/limit code can reach this adapter. The terminal case is
     * rejected at entry; no host exit is offered as a guest effect bridge. */
    fprintf(stderr, "native reference fixture stopped with code %u\n", code);
    exit((int)code);
}

static void check_limit(void) {
    if (++event_count > LIMIT) {
        ExitProcess(91);
    }
}

static void before_operation(void) {
    check_limit();
}

static int result(const char *operation, const char *table, int rc) {
    printf("{\"kind\":\"result\",\"operation\":\"%s\",\"table\":\"%s\",\"rc\":%d}\n",
           operation, table, rc);
    fflush(stdout);
    if (rc != 0) {
        ExitProcess(92);
    }
    return rc;
}

/* Generated verbatim from the authoritative Windows reference fixture, from
 * initialize() through run_case(). The producer records both full and slice
 * hashes. Callback identities, inputs and event ordering are shared exactly. */
#include "native-reference-corpus.inc"

int main(int argc, char **argv) {
    if (argc != 2 || !strcmp(argv[1], "terminal")) {
        return 94;
    }
    int status = run_case(argv[1]);
    printf("{\"kind\":\"native_resources\",\"allocations\":%d,\"reallocations\":%d,"
           "\"releases\":%d,\"live\":%d,\"held_locks\":%d}\n",
           domains[0].allocations, domains[0].reallocations, domains[0].releases,
           domains[0].live, domains[0].held);
    assert(!domains[0].live && !domains[0].held);
    assert(!domains[1].live && !domains[1].held);
    return status;
}
