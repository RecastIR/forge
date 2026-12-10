#include "upstream/zlib.h"
#include "workload.h"

_Static_assert(sizeof(uLong) == 4 && sizeof(z_size_t) == 8 && sizeof(Bytef *) == 8,
               "zlib Windows x64 ABI");

const A1Case a1_cases[A1_CASE_COUNT] = {
    {0, 1, 1, ZERO},
    {1, 1, 1, HIGH},
    {15, 1, 15, ALTERNATING},
    {16, 1, 16, INCREMENTAL},
    {17, 1, 17, FIXED_SEED},
    {5551, 1, 5551, HIGH},
    {5552, 1, 5552, ZERO},
    {5553, 1, 5553, INCREMENTAL},
    {11111, 0x024d0127, 11111, FIXED_SEED},
    {11111, 0x024d0127, 5552, FIXED_SEED},
};

__declspec(dllexport) uint32_t a1_adler32_case(uint32_t case_id, A1Workspace *workspace) {
    if (case_id >= A1_CASE_COUNT) {
        workspace->checksum = 0;
        workspace->status = 1;
        return 1;
    }

    const A1Case *test = &a1_cases[case_id];
    uint32_t offset = 0;
    uLong checksum = test->seed;
    do {
        uint32_t remaining = test->length - offset;
        uint32_t chunk = remaining < test->step ? remaining : test->step;
        checksum = adler32_z(checksum, workspace->payload + offset, chunk);
        offset += chunk;
    } while (offset < test->length);

    workspace->checksum = checksum;
    workspace->status = 0;
    return 0;
}
