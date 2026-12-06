/* Original RTP.1a host-only lifecycle probe. No guest addresses are used. */
#include "process.h"
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static int held;
static int live;
static int peak;
static int fail_next;
static int calls;
static int trace;
static _onexit_table_t *active;
static _onexit_table_t *other;

void _lock(int index) {
    assert(index == 8);
    assert(pthread_mutex_lock(&mutex) == 0);
    assert(held == 0);
    held = 1;
}

void _unlock(int index) {
    assert(index == 8 && held == 1);
    held = 0;
    assert(pthread_mutex_unlock(&mutex) == 0);
}

void *rtp_calloc(size_t count, size_t size) {
    if (fail_next) {
        fail_next = 0;
        return NULL;
    }

    void *result = calloc(count, size);
    if (result) {
        ++live;
        if (live > peak) {
            peak = live;
        }
    }
    return result;
}

void *rtp_realloc(void *pointer, size_t size) {
    assert(pointer != NULL);
    if (fail_next) {
        fail_next = 0;
        return NULL;
    }
    return realloc(pointer, size);
}

void rtp_free(void *pointer) {
    assert(pointer != NULL && live > 0);
    --live;
    free(pointer);
}

static int first(void) {
    assert(!held);
    trace = trace * 10 + 1;
    ++calls;
    return 0;
}

static int third(void) {
    assert(!held);
    trace = trace * 10 + 3;
    ++calls;
    return 0;
}

static int recursive_empty(void) {
    assert(!held);
    trace = trace * 10 + 4;
    ++calls;
    assert(!_execute_onexit_table(active));
    return 0;
}

static int recursive_new_batch(void) {
    assert(!held);
    trace = trace * 10 + 4;
    ++calls;
    assert(!_register_onexit_function(active, third));
    assert(!_execute_onexit_table(active));
    return 0;
}

static int register_allocation_failure(void) {
    assert(!held);
    trace = trace * 10 + 4;
    ++calls;
    fail_next = 1;
    assert(_register_onexit_function(active, third) == -1);
    assert(active->_first == NULL);
    return 0;
}

static int register_other_table(void) {
    assert(!held);
    trace = trace * 10 + 5;
    ++calls;
    assert(!_register_onexit_function(other, third));
    return 0;
}

static void prepare(_onexit_table_t *table) {
    assert(!live && !held);
    assert(!_initialize_onexit_table(table));
    calls = trace = peak = 0;
    active = table;
    assert(!_register_onexit_function(table, first));
}

int main(void) {
    _onexit_table_t table;
    _onexit_table_t second;
    prepare(&table);
    assert(!_register_onexit_function(&table, recursive_empty));
    assert(!_execute_onexit_table(&table));
    assert(trace == 41 && calls == 2 && !live && !held);
    int empty_trace = trace;

    prepare(&table);
    assert(!_register_onexit_function(&table, recursive_new_batch));
    assert(!_execute_onexit_table(&table));
    assert(trace == 431 && calls == 3 && !live && !held && peak == 2);
    int recursive_trace = trace;
    int recursive_peak = peak;

    prepare(&table);
    assert(!_register_onexit_function(&table, register_allocation_failure));
    assert(!_execute_onexit_table(&table));
    assert(trace == 41 && calls == 2 && !live && !held && !fail_next);
    int failure_trace = trace;

    prepare(&table);
    assert(!_initialize_onexit_table(&second));
    other = &second;
    assert(!_register_onexit_function(&table, register_other_table));
    assert(!_execute_onexit_table(&table));
    assert(trace == 51 && calls == 2 && live == 1 && !held);
    assert(!_execute_onexit_table(&second));
    assert(trace == 513 && calls == 3 && !live && !held);
    int cross_table_trace = trace;

    /* Documented lifecycle: fresh init before reuse after a completed drain. */
    assert(!_initialize_onexit_table(&table));
    assert(!_register_onexit_function(&table, first));
    assert(!_execute_onexit_table(&table));
    assert(!_initialize_onexit_table(&table));
    assert(!_register_onexit_function(&table, third));
    assert(!_execute_onexit_table(&table));
    assert(!live && !held);

    printf("{\"scenario_groups\":5,\"recursive_empty_trace\":%d,"
           "\"recursive_new_batch_trace\":%d,\"recursive_peak_allocations\":%d,"
           "\"registration_failure_trace\":%d,\"cross_table_trace\":%d,"
           "\"documented_reinitialization_sequence_passed\":true,"
           "\"final_live_allocations\":%d,\"final_lock_held\":%d}\n",
           empty_trace, recursive_trace, recursive_peak, failure_trace, cross_table_trace, live,
           held);
    return 0;
}
