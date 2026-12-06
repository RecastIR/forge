/* SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
 * Test the actual adapted growth branch using lowered integer bounds in the
 * provider's declaration shim. These are model bounds, not giant allocations.
 */
#include "process.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>

static int held, allocations, reallocations, releases, calls;

void _lock(int index) {
    assert(index == 8 && !held);
    held = 1;
}

void _unlock(int index) {
    assert(index == 8 && held);
    held = 0;
}

void *rtp_calloc(size_t count, size_t width) {
    assert(count == 32 && held);
    ++allocations;
    return calloc(count, width);
}

void *rtp_realloc(void *pointer, size_t bytes) {
    (void)pointer;
    (void)bytes;
    ++reallocations;
    assert(0 && "bounded growth must reject before allocator");
    return NULL;
}

void rtp_free(void *pointer) {
    assert(!held && pointer);
    ++releases;
    free(pointer);
}

static int callback(void) {
    assert(!held);
    ++calls;
    return 0;
}

int main(void) {
    _onexit_table_t table;
    assert(!_initialize_onexit_table(&table));
    for (int i = 0; i < 32; ++i) {
        assert(!_register_onexit_function(&table, callback));
    }
    _onexit_table_t before = table;
    assert(_register_onexit_function(&table, callback) == -1);
    assert(table._first == before._first && table._last == before._last);
    assert(table._end == before._end && !held && !reallocations);
    assert(!_execute_onexit_table(&table));
    assert(allocations == 1 && releases == 1 && calls == 32);
    printf("{\"growth_rejected_before_allocator\":true,\"preserved_callbacks\":%d,"
           "\"allocations\":%d,\"reallocations\":%d,\"releases\":%d,\"held\":%d}\n",
           calls, allocations, reallocations, releases, held);
    return 0;
}
