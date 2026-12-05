#include "candidates.h"

// Miss paths and the sorted resolver live in this translation unit. The research targets
// disable LTO, so timed loops reach them through an ordinary call, as generated code reaches
// the production resolver.
namespace forge::research {
    namespace {
        thread_local uint64_t scopeInvocation = 0;
        constexpr uint64_t emulatedThread = 0x5100;
        constexpr uint64_t emulatedInvocation = 0x5101;

        bool validScope(const ExecutionScope &scope) {
            if (scope.managed != &scope) {
                return false;
            }

            const auto active = scope.threads.find(scope.thread);
            return scopeInvocation != 0 && active != scope.threads.end() &&
                   active->second.invocation == scopeInvocation;
        }

        constexpr Failure runtimeFailure{Status::RuntimeFailure, 0, 0};
    } // namespace

    ExecutionScope::ExecutionScope() : thread(emulatedThread), managed(this) {
        threads[emulatedThread].invocation = emulatedInvocation;
        scopeInvocation = emulatedInvocation;
    }

    ExecutionScope::~ExecutionScope() { scopeInvocation = 0; }

    template <Ladder Level>
    uint8_t *resolveSorted(SortedResolver<Level> &resolver, uint64_t address, uint32_t width,
                           uint32_t access) {
        if constexpr (Level == Ladder::Lookup) {
            const auto *region = resolver.space.find(address);
            return region ? region->native + (address - region->guest) : nullptr;
        } else if constexpr (Level == Ladder::Checked) {
            const auto resolution = resolver.space.resolve(address, width, access);

            if (!resolution.region) {
                resolver.lastFailure = resolution.failure;
                return nullptr;
            }

            return resolution.region->native + (address - resolution.region->guest);
        } else if constexpr (Level == Ladder::Scoped) {
            if (!validScope(resolver.scope)) {
                resolver.lastFailure = runtimeFailure;
                return nullptr;
            }

            SortedResolver<Ladder::Checked> checked(resolver.space, resolver.scope);
            auto *bytes = resolveSorted(checked, address, width, access);
            resolver.lastFailure = checked.lastFailure;
            return bytes;
        } else {
            try {
                const std::lock_guard lock(resolver.scope.mutex);
                SortedResolver<Ladder::Scoped> scoped(resolver.space, resolver.scope);
                auto *bytes = resolveSorted(scoped, address, width, access);
                resolver.lastFailure = scoped.lastFailure;
                return bytes;
            } catch (...) {
                resolver.lastFailure = runtimeFailure;
                return nullptr;
            }
        }
    }

    template <size_t Capacity, Defect Flaw>
    uint8_t *RegionCache<Capacity, Flaw>::fill(uint64_t address, uint32_t width, uint32_t access) {
        FORGE_REGION_CACHE_COUNT(counters.misses);

        // A defective cache keeps entries across revisions. Every correct cache drops them.
        // A flush counts only when the cache held a tag, not on its first use.
        if (!current() && Flaw != Defect::IgnoreRevision) {
            if (tagSpace != 0) {
                FORGE_REGION_CACHE_COUNT(counters.flushes);
            }

            entries.fill({});
            next = 0;
            recent = 0;
        }

        tagSpace = space.id();
        tagRevision = space.revision();
        const auto resolution = space.resolve(address, width, access);

        if (!resolution.region) {
            lastFailure = resolution.failure;

            FORGE_REGION_CACHE_COUNT(lastFailure.status == Status::Fault ? counters.faults
                                                                         : counters.unsupported);
            return nullptr;
        }

        // Only a successful general resolution fills an entry. The region is one effective
        // access run, so the entry describes exactly its range and permission class.
        const auto &region = *resolution.region;
        entries[next] = {region.guest, region.size, region.permissions, region.native};
        recent = next;
        next = (next + 1) % Capacity;
        FORGE_REGION_CACHE_COUNT(counters.filled);
        return region.native + (address - region.guest);
    }

    template uint8_t *resolveSorted(SortedResolver<Ladder::Lookup> &, uint64_t, uint32_t, uint32_t);
    template uint8_t *resolveSorted(SortedResolver<Ladder::Checked> &, uint64_t, uint32_t,
                                    uint32_t);
    template uint8_t *resolveSorted(SortedResolver<Ladder::Scoped> &, uint64_t, uint32_t, uint32_t);
    template uint8_t *resolveSorted(SortedResolver<Ladder::Locked> &, uint64_t, uint32_t, uint32_t);

    template class RegionCache<1>;
    template class RegionCache<4>;
    template class RegionCache<8>;
    template class RegionCache<16>;
    template class RegionCache<1, Defect::IgnoreRevision>;
    template class RegionCache<1, Defect::IgnoreWidth>;
    template class RegionCache<1, Defect::IgnorePermission>;
} // namespace forge::research
