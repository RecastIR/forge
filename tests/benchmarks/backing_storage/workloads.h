#ifndef FORGE_TESTS_BACKING_STORAGE_WORKLOADS_H
#define FORGE_TESTS_BACKING_STORAGE_WORKLOADS_H

#include "traces.h"

#include <cstdint>
#include <span>
#include <string_view>
#include <vector>

namespace forge::research {
    struct Range {
        uint64_t address;
        uint64_t size;
    };

    // One timed unit of a workload. Operation steps apply their ops in order. A sweep reads
    // every byte of its ranges through resolved spans. A chase follows guest pointers. A
    // checkpoint only marks where an observation run records resources.
    struct Step {
        enum class Kind : uint8_t { Operations, Sweep, Chase, Checkpoint };

        Kind kind = Kind::Operations;
        std::string_view phase; // The lifecycle cost this step is charged to.
        std::vector<Op> ops;
        std::vector<Range> ranges;
        uint64_t passes = 0;
        uint64_t start = 0;
        uint64_t hops = 0;
        uint64_t pages = 0;    // Guest pages the step commits, decommits, touches or reads.
        uint64_t expected = 0; // The sweep checksum, or the address a chase ends at.
    };

    struct Workload {
        std::vector<Step> steps;
        uint64_t peakCommittedBytes = 0;
    };

    struct CaseSpec {
        std::string_view id;
        std::string_view family;
        std::string_view shape;
        uint64_t reservedBytes; // The largest total guest reservation.
        Workload (*build)();
    };

    std::span<const CaseSpec> cases();
    const CaseSpec *findCase(std::string_view id);
    // Whether the candidate runs the case. An eager control would materialize a multi-gigabyte
    // reservation, so it skips those cases.
    bool runsCase(const CaseSpec &spec, bool eager);
    void listCases();
} // namespace forge::research

#endif
