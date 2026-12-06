#include "candidates.h"
#include "loops.h"
#include "production.h"

// Code-size probes. Each function is one qword load or store through a candidate, compiled
// with the timing build's flags. The orchestrator disassembles them to count instructions;
// nothing calls them.
using namespace forge::research;

extern "C" {
uint64_t forgeRegionCacheLoadNative(NativeAccess *candidate, uint64_t address) {
    return loops::loadQword(*candidate, address);
}

uint64_t forgeRegionCacheLoadProduction(ProductionAccess *candidate, uint64_t address) {
    return loops::loadQword(*candidate, address);
}

uint64_t forgeRegionCacheLoadSorted(SortedResolver<Ladder::Checked> *candidate, uint64_t address) {
    return loops::loadQword(*candidate, address);
}

uint64_t forgeRegionCacheLoadLastRun(RegionCache<1> *candidate, uint64_t address) {
    return loops::loadQword(*candidate, address);
}

uint64_t forgeRegionCacheLoadAssoc4(RegionCache<4> *candidate, uint64_t address) {
    return loops::loadQword(*candidate, address);
}

uint64_t forgeRegionCacheLoadAssoc8(RegionCache<8> *candidate, uint64_t address) {
    return loops::loadQword(*candidate, address);
}

uint64_t forgeRegionCacheLoadAssoc16(RegionCache<16> *candidate, uint64_t address) {
    return loops::loadQword(*candidate, address);
}

void forgeRegionCacheStoreLastRun(RegionCache<1> *candidate, uint64_t address, uint64_t value) {
    loops::storeQword(*candidate, address, value);
}

void forgeRegionCacheStoreProduction(ProductionAccess *candidate, uint64_t address,
                                     uint64_t value) {
    loops::storeQword(*candidate, address, value);
}
}
