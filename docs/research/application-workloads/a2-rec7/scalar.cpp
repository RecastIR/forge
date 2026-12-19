// Native test callback only. No PE, generated code, or guest entry.
#include "core/process_image.h"

#include <cstdio>
#include <cstring>
#include <stdexcept>

namespace {
    using namespace forge::runtime;
    constexpr uint64_t cell = 0x3000;
    constexpr uint64_t value = 0x12345678fedcba98ULL;
    constexpr uint8_t bytes[]{0x98, 0xba, 0xdc, 0xfe, 0x78, 0x56, 0x34, 0x12};

    void require(bool ok, const char *why) {
        if (!ok) {
            throw std::runtime_error(why);
        }
    }

    void readScalar(forge_rt_execution *context) {
        // The slow path publishes the complete outcome on failure. Consume
        // a successful borrow immediately and report the host observation.
        uint64_t sampled = 0;
        if (const auto *source = forge_rt_resolve_process_scalar(context, cell, 8, FORGE_RT_READ)) {
            std::memcpy(&sampled, source, sizeof(sampled));
            context->result = {FORGE_RT_RETURNED, FORGE_RT_OK, sampled, {}, 0};
        }
    }

    forge_rt_process_result probe(uint64_t count) {
        // At six bytes only byte seven is absent. Byte eight is mapped.
        const uint64_t tail = count == 6 ? 7 : 4;
        const forge_rt_backing backings[]{{count, bytes, nullptr, 0},
                                          {8 - tail, bytes + tail, nullptr, 0}};
        const forge_rt_region_template regions[]{{cell, count, 0, 0, FORGE_RT_READ},
                                                 {cell + tail, 8 - tail, 1, 0, FORGE_RT_READ}};
        const auto rows = count == 8 ? 1U : 2U;
        const forge_rt_artifact artifact{FORGE_RT_ARTIFACT_VERSION,
                                         cell,
                                         16,
                                         14,
                                         15,
                                         backings,
                                         rows,
                                         regions,
                                         rows,
                                         nullptr,
                                         0,
                                         readScalar};
        require(checkArtifact(artifact) == FORGE_RT_OK, "bad host fixture");
        ProcessImage image(artifact);
        try {
            require(image.prepare() == FORGE_RT_OK &&
                        image.reservePrimaryStackSlot() == FORGE_RT_OK,
                    "image preparation");
            image.instance.managedExecution = &image.execution.view;
        } catch (...) {
            require(image.retire() == FORGE_RT_OK, "preparation rollback");
            throw;
        }

        const auto result = image.run();
        require(image.retire() == FORGE_RT_OK && !executingInvocation, "invocation retirement");
        return result;
    }
} // namespace

int main() try {
    const auto gap = probe(6);
    require(gap.kind == FORGE_RT_EXECUTION_FAULT && gap.fault == FORGE_RT_FAULT_MEMORY &&
                gap.status == FORGE_RT_GUEST_FAULT && gap.memory.address == cell + 6 &&
                gap.memory.access == FORGE_RT_READ &&
                gap.memory.reason == FORGE_RT_FAULT_UNMAPPED && !gap.value,
            "missing seventh byte");

    const auto split = probe(4);
    require(split.kind == FORGE_RT_UNSUPPORTED && split.status == FORGE_RT_OK && !split.fault &&
                !split.value && !split.memory.access && !split.memory.reason &&
                !split.memory.address,
            "readable split scalar");

    const auto whole = probe(8);
    require(whole.kind == FORGE_RT_RETURNED && whole.status == FORGE_RT_OK && whole.value == value,
            "successful qword");
    std::puts("native resolver: gap at +6, readable split, full 64-bit sample passed");
} catch (const std::exception &error) {
    std::fprintf(stderr, "%s\n", error.what());
    return 1;
}
