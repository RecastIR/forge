#ifndef FORGE_TESTS_BACKING_STORAGE_VERIFY_H
#define FORGE_TESTS_BACKING_STORAGE_VERIFY_H

namespace forge::research {
    // Runs every conformance check for every candidate and emits one record per check. Returns
    // false if any comparison or property failed or any negative control went undetected.
    bool runVerification();
} // namespace forge::research

#endif
