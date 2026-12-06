#ifndef FORGE_TESTS_BACKING_STORAGE_MEASURE_H
#define FORGE_TESTS_BACKING_STORAGE_MEASURE_H

#include "candidates.h"
#include "workloads.h"

#include <cstdint>

namespace forge::research {
    // Time one case for one candidate: one cold run and `samples` further runs, each on a
    // fresh store and guest space. Emits one record per lifecycle phase.
    void timeCase(const CaseSpec &spec, const CandidateSpec &candidate, uint32_t process,
                  uint32_t samples);
    // Run one case once and record guest, store and host resources at each checkpoint.
    void observeCase(const CaseSpec &spec, const CandidateSpec &candidate);
    // Record what one host reclamation mode does to a decommitted mapped range. With
    // `interior`, one guest page of every host page stays committed, so no host page is idle.
    void observeReclamation(Reclaim mode, bool interior);
} // namespace forge::research

#endif
