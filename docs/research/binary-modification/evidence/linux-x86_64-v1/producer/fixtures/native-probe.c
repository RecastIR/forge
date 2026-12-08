/* Original PATCH.0 research fixture. The fields model guest state; they are
 * not the host's physical registers or Forge's GuestContext ABI. */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>

typedef struct {
    uint64_t argument;
    uint64_t result;
    uint64_t rbx;
    uint64_t flags;
    uint64_t rsp;
    uint64_t memory[2];
} State;

typedef void (*Implementation)(State *);

typedef struct {
    uint64_t guest_entry;
    unsigned argument_count;
    Implementation implementation;
} Replacement;

static void original(State *state) {
    state->result = state->argument + 2;
    state->memory[0] = state->result;
}

static void replacement(State *state) {
    state->result = state->argument + 5;
    state->memory[0] = state->result;
}

static void bad_preserved_state(State *state) {
    replacement(state);
    state->rbx ^= UINT64_C(1);
}

static void observe(const char *name, Replacement selected) {
    State state = {7, 0, UINT64_C(0x1122334455667788), 0x202, 0x8000,
                   {0, UINT64_C(0xdeadbeef)}};
    unsigned invoked = 0;
    const char *status = "rejected-signature";

    if (selected.guest_entry == UINT64_C(0x140001000) && selected.argument_count == 1) {
        selected.implementation(&state);
        invoked = 1;
        status = "returned";
    }

    printf("{\"case\":\"%s\",\"status\":\"%s\",\"guest_entry\":%" PRIu64
           ",\"argument_count\":%u,\"invoked\":%u,\"argument\":%" PRIu64
           ",\"result\":%" PRIu64 ",\"rbx\":%" PRIu64 ",\"flags\":%" PRIu64
           ",\"rsp\":%" PRIu64 ",\"memory\":[%" PRIu64 ",%" PRIu64 "]}\n",
           name, status, selected.guest_entry, selected.argument_count, invoked,
           state.argument, state.result, state.rbx, state.flags, state.rsp,
           state.memory[0], state.memory[1]);
}

int main(void) {
    observe("original", (Replacement){UINT64_C(0x140001000), 1, original});
    observe("replacement", (Replacement){UINT64_C(0x140001000), 1, replacement});
    observe("bad-preserved-state", (Replacement){UINT64_C(0x140001000), 1, bad_preserved_state});
    observe("bad-signature", (Replacement){UINT64_C(0x140001000), 2, replacement});
    return 0;
}
