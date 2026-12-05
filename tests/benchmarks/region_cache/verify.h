#ifndef FORGE_TESTS_REGION_CACHE_VERIFY_H
#define FORGE_TESTS_REGION_CACHE_VERIFY_H

namespace forge::research {
    // Run every correctness trace against the oracle, each semantic candidate, the production
    // resolver and the negative controls. Emits one JSON line per comparison. Returns true
    // only when every comparison passed and every negative control was detected.
    bool runVerification();

    // Statistics builds only: scripted access sequences with exact expected cache counters.
    bool runCounterScenarios();
} // namespace forge::research

#endif
