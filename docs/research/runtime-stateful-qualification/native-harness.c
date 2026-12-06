/* SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
 * Original RTP.2b host-owned research fixture. No guest addresses are used.
 */
#include "process.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    int held;
    int live;
    int peak;
    int allocations;
    int reallocations;
    int releases;
    int fail_next;
    int error;
    int calls;
    char trace[512];
} Domain;

typedef struct {
    void *pointer;
    size_t bytes;
    int domain;
} Allocation;

static Domain domains[2];
static Allocation allocations[64];
static int domain;
static _onexit_table_t *active;
static _onexit_table_t *other;
static int terminal_signal;

static Allocation *find_allocation(void *pointer) {
    for (size_t i = 0; i < 64; ++i) {
        if (allocations[i].pointer == pointer) {
            return &allocations[i];
        }
    }
    return NULL;
}

void _lock(int index) {
    assert(index == 8 && domains[domain].held == 0);
    domains[domain].held = 1;
}

void _unlock(int index) {
    assert(index == 8 && domains[domain].held == 1);
    domains[domain].held = 0;
}

static int allocation_failure(void) {
    if (!domains[domain].fail_next) {
        return 0;
    }
    domains[domain].fail_next = 0;
    domains[domain].error = 12;
    return 1;
}

void *rtp_calloc(size_t count, size_t size) {
    assert(domains[domain].held);
    assert(size && count <= 1024 * 1024 / size);
    if (allocation_failure()) {
        return NULL;
    }
    Allocation *entry = find_allocation(NULL);
    assert(entry);
    entry->pointer = calloc(count, size);
    assert(entry->pointer);
    entry->bytes = count * size;
    entry->domain = domain;
    ++domains[domain].allocations;
    ++domains[domain].live;
    if (domains[domain].live > domains[domain].peak) {
        domains[domain].peak = domains[domain].live;
    }
    return entry->pointer;
}

void *rtp_realloc(void *pointer, size_t size) {
    Allocation *entry = find_allocation(pointer);
    assert(pointer && entry && entry->domain == domain);
    assert(domains[domain].held && size > entry->bytes && size <= 1024 * 1024);
    if (allocation_failure()) {
        return NULL;
    }
    /* Always move: exercise table pointer repair deterministically. */
    void *replacement = malloc(size);
    assert(replacement);
    memcpy(replacement, pointer, entry->bytes);
    free(pointer);
    entry->pointer = replacement;
    entry->bytes = size;
    ++domains[domain].reallocations;
    return replacement;
}

void rtp_free(void *pointer) {
    Allocation *entry = find_allocation(pointer);
    assert(pointer && entry && entry->domain == domain && !domains[domain].held);
    --domains[domain].live;
    ++domains[domain].releases;
    free(pointer);
    *entry = (Allocation){0};
}

static int record(char identity) {
    Domain *owner = &domains[domain];
    assert(!owner->held && owner->calls < (int)sizeof(owner->trace) - 1);
    owner->trace[owner->calls++] = identity;
    owner->trace[owner->calls] = 0;
    return 73;
}

static int first(void) { return record('1'); }
static int second(void) { return record('2'); }
static int third(void) { return record('3'); }
static int counter(void) { return record('C'); }

static int register_active(void) {
    record('4');
    assert(!_register_onexit_function(active, third));
    return 0;
}

static int nested_empty(void) {
    record('5');
    assert(!_execute_onexit_table(active));
    return 0;
}

static int nested_new(void) {
    record('6');
    assert(!_register_onexit_function(active, third));
    assert(!_execute_onexit_table(active));
    return 0;
}

static int register_other(void) {
    record('7');
    assert(!_register_onexit_function(other, third));
    return 0;
}

static int register_other_domain(void) {
    record('8');
    assert(domain == 0);
    domain = 1;
    assert(!_register_onexit_function(other, second));
    domain = 0;
    return 0;
}

static int reinitialize_detached(void) {
    record('9');
    assert(!_initialize_onexit_table(active));
    return 0;
}

static int fail_registration(void) {
    record('A');
    domains[domain].fail_next = 1;
    assert(_register_onexit_function(active, third) == -1);
    assert(!active->_first && !domains[domain].held);
    return 0;
}

static int nested_other(void) {
    record('B');
    assert(!_execute_onexit_table(other));
    return 0;
}

static int simulated_terminal(void) {
    record('T');
    terminal_signal = 1;
    return 0;
}

static void reset(void) {
    assert(!domains[0].live && !domains[1].live);
    assert(!domains[0].held && !domains[1].held);
    memset(domains, 0, sizeof(domains));
    memset(allocations, 0, sizeof(allocations));
    domain = 0;
}

static void prepare(_onexit_table_t *table) {
    reset();
    assert(!_initialize_onexit_table(table));
    active = table;
}

static void emit(const char *name, const char *classification) {
    printf("{\"case\":\"%s\",\"classification\":\"%s\","
           "\"trace\":[\"%s\",\"%s\"],\"calls\":[%d,%d],"
           "\"live\":[%d,%d],\"peak\":[%d,%d],\"allocations\":[%d,%d],"
           "\"reallocations\":[%d,%d],\"releases\":[%d,%d],"
           "\"locks\":[%d,%d],\"test_error_slots\":[%d,%d]}\n",
           name, classification, domains[0].trace, domains[1].trace,
           domains[0].calls, domains[1].calls, domains[0].live, domains[1].live,
           domains[0].peak, domains[1].peak, domains[0].allocations,
           domains[1].allocations, domains[0].reallocations,
           domains[1].reallocations, domains[0].releases, domains[1].releases,
           domains[0].held, domains[1].held, domains[0].error, domains[1].error);
    assert(!fflush(stdout));
}

static void run_callback(_onexit_t callback, const char *expected, const char *name) {
    _onexit_table_t table;
    prepare(&table);
    assert(!_register_onexit_function(&table, first));
    assert(!_register_onexit_function(&table, callback));
    assert(!_execute_onexit_table(&table));
    assert(!strcmp(domains[0].trace, expected));
    emit(name, "MinGW implementation characterization");
    if (table._first) {
        assert(!_execute_onexit_table(&table));
        assert(!strcmp(domains[0].trace, "413"));
        emit("reentry_later_batch", "MinGW implementation characterization");
    }
}

int main(void) {
    _onexit_table_t table, second_table;
    prepare(&table);
    assert(!_execute_onexit_table(&table));
    emit("empty", "documented lifecycle");

    prepare(&table);
    assert(!_register_onexit_function(&table, first));
    assert(!_register_onexit_function(&table, first));
    assert(!_register_onexit_function(&table, second));
    assert(!_execute_onexit_table(&table));
    assert(!strcmp(domains[0].trace, "211"));
    emit("lifo_duplicate_ignored_return", "documented lifecycle");

    prepare(&table);
    for (int i = 0; i < 129; ++i) {
        assert(!_register_onexit_function(&table, counter));
    }
    assert(table._end - table._first == 256 && domains[0].reallocations == 3);
    assert(!_execute_onexit_table(&table) && domains[0].calls == 129);
    emit("growth_moving_reallocation", "instrumented allocator");

    prepare(&table);
    domains[0].fail_next = 1;
    assert(_register_onexit_function(&table, first) == -1);
    assert(!table._first && !table._last && !table._end && !domains[0].held);
    emit("initial_allocation_failure", "instrumented allocator");

    prepare(&table);
    for (int i = 0; i < 32; ++i) {
        assert(!_register_onexit_function(&table, counter));
    }
    _onexit_table_t before = table;
    domains[0].fail_next = 1;
    assert(_register_onexit_function(&table, first) == -1);
    assert(table._first == before._first && table._last == before._last);
    assert(table._end == before._end && !domains[0].held);
    assert(!_execute_onexit_table(&table) && domains[0].calls == 32);
    emit("failed_growth_preserves_registrations", "instrumented allocator");

    run_callback(register_active, "41", "reentry_detaches_batch");
    run_callback(nested_empty, "51", "nested_same_empty");
    run_callback(nested_new, "631", "nested_same_new_batch");
    run_callback(fail_registration, "A1", "reentry_allocation_failure");
    run_callback(reinitialize_detached, "91", "reinitialize_detached_empty");

    prepare(&table);
    assert(!_initialize_onexit_table(&second_table));
    other = &second_table;
    assert(!_register_onexit_function(&table, first));
    assert(!_register_onexit_function(&table, register_other));
    assert(!_execute_onexit_table(&table));
    assert(!strcmp(domains[0].trace, "71") && domains[0].live == 1);
    assert(!_execute_onexit_table(&second_table));
    assert(!strcmp(domains[0].trace, "713"));
    emit("cross_table_registration_shared_allocator", "MinGW implementation characterization");

    prepare(&table);
    assert(!_initialize_onexit_table(&second_table));
    other = &second_table;
    assert(!_register_onexit_function(&second_table, third));
    assert(!_register_onexit_function(&table, first));
    assert(!_register_onexit_function(&table, nested_other));
    assert(!_execute_onexit_table(&table));
    assert(!strcmp(domains[0].trace, "B31"));
    emit("nested_other_table", "MinGW implementation characterization");

    prepare(&table);
    assert(!_initialize_onexit_table(&second_table));
    other = &second_table;
    assert(!_register_onexit_function(&table, first));
    assert(!_register_onexit_function(&table, register_other_domain));
    assert(!_execute_onexit_table(&table));
    assert(!strcmp(domains[0].trace, "81") && domains[1].live == 1);
    assert(!domains[0].live && domains[0].releases == 1);
    domain = 1;
    assert(!_execute_onexit_table(&second_table));
    assert(!strcmp(domains[1].trace, "2"));
    domains[1].fail_next = 1;
    assert(_register_onexit_function(&second_table, first) == -1);
    assert(domains[1].error == 12 && domains[0].error == 0);
    emit("independent_domains_same_code", "test domain adapter; not CRT errno qualification");

    prepare(&table);
    _onexit_table_t *alias = &table;
    assert(!_register_onexit_function(&table, first));
    assert(!_register_onexit_function(alias, second));
    assert(!_execute_onexit_table(alias) && !strcmp(domains[0].trace, "21"));
    emit("shared_instance_alias", "documented lifecycle");
    assert(!_initialize_onexit_table(&table));
    assert(!_register_onexit_function(&table, third));
    assert(!_execute_onexit_table(&table) && !strcmp(domains[0].trace, "213"));
    emit("explicit_reinitialization", "documented lifecycle");

    prepare(&table);
    assert(!_register_onexit_function(&table, first));
    rtp_free(table._first);
    assert(!_initialize_onexit_table(&table));
    assert(!domains[0].calls && !domains[0].live);
    emit("owner_retirement_without_callbacks", "test owner teardown; no upstream retirement API");

    prepare(&table);
    assert(!_register_onexit_function(&table, first));
    assert(!_register_onexit_function(&table, simulated_terminal));
    assert(!_execute_onexit_table(&table));
    assert(terminal_signal && !strcmp(domains[0].trace, "T1"));
    emit("returning_terminal_signal_does_not_stop_dispatch",
         "negative terminal model; no nonlocal transfer executed");
    reset();
    return 0;
}
