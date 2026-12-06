#ifndef FORGE_TESTS_BACKING_STORAGE_CANDIDATES_H
#define FORGE_TESTS_BACKING_STORAGE_CANDIDATES_H

#include "backing_store.h"
#include "host_memory.h"
#include "range_store.h"

#include <memory>
#include <span>
#include <string_view>

namespace forge::research {
    struct CandidateSpec {
        std::string_view name;
        std::string_view family;    // ordinary-chunks, bounded-arenas, native-vm or control.
        std::string_view mechanism; // One line for result records.
        bool control;               // Shown for contrast. Not a candidate for recommendation.
        bool eager;                 // Materializes the whole reservation when it is reserved.
        bool commitAcquires;        // A commit takes at least one host step that can fail.
    };

    std::span<const CandidateSpec> candidates();
    const CandidateSpec *findCandidate(std::string_view name);

    // Mapped candidates under the other host reclamation modes, named `candidate+mode`. They
    // run the conformance traces but are not measured cases.
    std::span<const std::string_view> reclaimVariants();

    // A store defect for negative controls. Only some candidates can express it.
    enum class StoreDefect : uint8_t { None, SkipRecommitZero, AdviseSharedHostPage };

    // The store borrows the host, which must outlive it. Accepts a catalog name or a reclaim
    // variant. Throws for an unknown name.
    std::unique_ptr<BackingStore> makeStore(std::string_view name, Host &host,
                                            StoreDefect defect = StoreDefect::None);
    // The native VM candidate with a chosen reclamation mode, for reclamation observations.
    std::unique_ptr<RangeStore> makeMappedStore(Host &host, Reclaim reclaim);
} // namespace forge::research

#endif
