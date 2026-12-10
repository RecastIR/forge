#include "workload.h"

#include <fcntl.h>
#include <io.h>
#include <stdio.h>
#include <string.h>

static void initialize(A1Workspace *workspace, const A1Case *test) {
    memset(workspace, 0xcc, sizeof(*workspace));
    workspace->status = UINT32_MAX;
    workspace->checksum = UINT32_MAX;
    memset(workspace->leading, 0xa5, A1_GUARD);
    memset(workspace->trailing, 0x5a, A1_GUARD);

    uint32_t random = UINT32_C(0x13579bdf);
    for (uint32_t i = 0; i < test->length; ++i) {
        uint8_t byte = 0;
        switch (test->pattern) {
        case ZERO:
            break;
        case HIGH:
            byte = 255;
            break;
        case ALTERNATING:
            byte = (i & 1u) ? 0x55 : 0xaa;
            break;
        case INCREMENTAL:
            byte = (uint8_t)i;
            break;
        case FIXED_SEED:
            random ^= random << 13;
            random ^= random >> 17;
            random ^= random << 5;
            byte = (uint8_t)random;
            break;
        }
        workspace->payload[i] = byte;
    }
}

static int write_u32(uint32_t value) {
    uint8_t bytes[4];
    for (unsigned i = 0; i < 4; ++i) {
        bytes[i] = (uint8_t)(value >> (8u * i));
    }
    return fwrite(bytes, 1, sizeof(bytes), stdout) == sizeof(bytes);
}

int main(void) {
    static A1Workspace workspace;
    if (_setmode(_fileno(stdout), _O_BINARY) == -1) {
        return 2;
    }

    for (uint32_t id = 0; id < A1_CASE_COUNT; ++id) {
        initialize(&workspace, &a1_cases[id]);
        uint32_t returned = a1_adler32_case(id, &workspace);
        if (fwrite("A1V1", 1, 4, stdout) != 4 || !write_u32(id) || !write_u32(returned) ||
            !write_u32(workspace.status) || !write_u32(workspace.checksum) ||
            fwrite(workspace.leading, 1, A1_GUARD, stdout) != A1_GUARD ||
            fwrite(workspace.payload, 1, A1_CAPACITY, stdout) != A1_CAPACITY ||
            fwrite(workspace.trailing, 1, A1_GUARD, stdout) != A1_GUARD) {
            return 2;
        }
        if (returned != 0 || workspace.status != 0) {
            return 1;
        }
    }
    return fflush(stdout) == 0 ? 0 : 2;
}
