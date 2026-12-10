#ifndef A1_WORKLOAD_H
#define A1_WORKLOAD_H

#include <stddef.h>
#include <stdint.h>

enum { A1_CAPACITY = 11111, A1_GUARD = 32, A1_CASE_COUNT = 10 };

enum A1Pattern { ZERO, HIGH, ALTERNATING, INCREMENTAL, FIXED_SEED };

typedef struct {
    uint32_t length;
    uint32_t seed;
    uint32_t step;
    enum A1Pattern pattern;
} A1Case;

typedef struct {
    uint32_t status;
    uint32_t checksum;
    uint8_t leading[A1_GUARD];
    uint8_t payload[A1_CAPACITY];
    uint8_t trailing[A1_GUARD];
    uint8_t reserved;
} A1Workspace;

_Static_assert(offsetof(A1Workspace, status) == 0 && offsetof(A1Workspace, checksum) == 4 &&
                   offsetof(A1Workspace, leading) == 8 && offsetof(A1Workspace, payload) == 40 &&
                   offsetof(A1Workspace, trailing) == 11151 &&
                   offsetof(A1Workspace, reserved) == 11183 && sizeof(A1Workspace) == 11184 &&
                   _Alignof(A1Workspace) == 4,
               "workspace layout");
extern const A1Case a1_cases[A1_CASE_COUNT];
uint32_t a1_adler32_case(uint32_t case_id, A1Workspace *workspace);

#endif
