// Bounded admission observations for MEM.G10a. Link this unchanged probe against each
// revision's runtime archive and headers. It never attempts stale-code execution.
#include "core/instance.h"

#include <array>
#include <cstdio>
#include <cstdlib>
#include <memory>

namespace {
    using namespace forge::runtime;
    constexpr uint64_t base = 0x150000000;
    constexpr uint32_t rx = FORGE_RT_READ | FORGE_RT_EXECUTE;

    void observe(const char *name, forge_rt_status status, const AddressSpace &space,
                 uint64_t claim) {
        std::printf("{\"case\":\"%s\",\"status\":%u,\"claim_after\":%llu,"
                    "\"allocations\":%zu,\"backings\":%zu,\"views\":%zu,"
                    "\"page_runs\":%zu,\"committed_bytes\":%llu}\n",
                    name, status, static_cast<unsigned long long>(claim),
                    space.allocations().size(), space.backings().size(), space.views().size(),
                    space.pageRuns().size(), static_cast<unsigned long long>(space.committed()));
    }

    void borrowed(bool mutableBacking) {
        const std::array<uint8_t, 8> code{0xc3};
        uint64_t claim = 0;
        const forge_rt_image_region row{base, code.size(), code.data(), rx,
                                        mutableBacking ? &claim : nullptr};
        const forge_rt_image image{base, code.size(), &row, 1};
        forge_rt_instance *raw = nullptr;
        if (forge_rt_create(FORGE_RT_ABI_VERSION, &raw) != FORGE_RT_OK) {
            std::abort();
        }
        const std::unique_ptr<forge_rt_instance, decltype(&forge_rt_destroy)> instance(
            raw, forge_rt_destroy);
        const auto status = forge_rt_register_image(raw, &image);
        observe(mutableBacking ? "borrowed-writable-claim" : "borrowed-null-claim", status,
                raw->addressSpace, claim);
    }

    void internal(bool mutableBacking, bool writableClaim) {
        const std::array<uint8_t, 8> code{0xc3};
        uint64_t claim = 0;
        const BackingSource source{code.data(),
                                   code.size(),
                                   BackingKind::ImageTemplate,
                                   mutableBacking ? StorageOwner::Occurrence
                                                  : StorageOwner::Artifact,
                                   1,
                                   writableClaim ? &claim : nullptr};
        const forge_rt_image_region row{base, code.size(), code.data(), rx, source.claim};
        const forge_rt_image image{base, code.size(), &row, 1};
        const RowPlacement placement{0, 0};
        AddressSpace space;
        const auto status = space.publish({image,
                                           AllocationKind::ManagedImage,
                                           AllocationOwner::Occurrence,
                                           ReleaseRule::Retirement,
                                           nullptr,
                                           {{&source, 1}, {&placement, 1}}});
        const auto *name = !mutableBacking ? "internal-immutable-template"
                           : writableClaim ? "internal-mutable-template-claim"
                                           : "internal-mutable-template-no-claim";
        observe(name, status, space, claim);
    }

    void managed(bool mutableBacking) {
        const std::array<uint8_t, 8> code{0xc3};
        const forge_rt_backing backing{code.size(), mutableBacking ? nullptr : code.data(), nullptr,
                                       0};
        const forge_rt_region_template row{base, code.size(), 0, 0, rx};
        const forge_rt_artifact artifact{
            FORGE_RT_ARTIFACT_VERSION,  base, code.size(), 0, 0, &backing, 1, &row, 1, nullptr, 0,
            [](forge_rt_execution *) {}};
        forge_rt_process *raw = nullptr;
        if (forge_rt_process_create(FORGE_RT_ABI_VERSION, &raw) != FORGE_RT_OK) {
            std::abort();
        }
        const std::unique_ptr<forge_rt_process, decltype(&forge_rt_process_destroy)> process(
            raw, forge_rt_process_destroy);
        const auto status = forge_rt_process_register(raw, &artifact);
        forge_rt_process_state state = 0;
        if (forge_rt_process_get_state(raw, &state) != FORGE_RT_OK) {
            std::abort();
        }
        std::printf("{\"case\":\"%s\",\"status\":%u,\"process_state\":%u}\n",
                    mutableBacking ? "managed-mutable-template" : "managed-immutable-template",
                    status, state);
    }
} // namespace

int main() {
    borrowed(false);
    borrowed(true);
    internal(false, false);
    internal(true, true);
    internal(true, false);
    managed(false);
    managed(true);
}
