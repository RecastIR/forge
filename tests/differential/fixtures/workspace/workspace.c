#include "streams.h"

#include <inttypes.h>
#include <stdint.h>

extern unsigned char workspace_bytes[11184];
extern uint64_t workspace_case(uint32_t id, unsigned char *workspace);

int main(void) {
    if (!open_binary_streams()) {
        return 2;
    }
    for (uint32_t id = 0; id < 4; ++id) {
        unsigned char initialized[11184];
        for (uint32_t i = 0; i < 11184; ++i) {
            initialized[i] = workspace_bytes[i] = (unsigned char)((37 * i + 53 * id + 17) & 255);
        }
        const uint64_t returned = workspace_case(id, workspace_bytes);
        if (printf("WSV1 %" PRIu32 " %016" PRIx64 " ", id, returned) < 0) {
            return 2;
        }
        for (uint32_t i = 0; i < 11184; ++i) {
            if (printf("%02x", (unsigned)initialized[i]) < 0) {
                return 2;
            }
        }
        if (putchar(' ') == EOF) {
            return 2;
        }
        for (uint32_t i = 0; i < 11184; ++i) {
            if (printf("%02x", (unsigned)workspace_bytes[i]) < 0) {
                return 2;
            }
        }
        if (putchar('\n') == EOF) {
            return 2;
        }
    }
    return fflush(stdout) == 0 ? 0 : 2;
}
