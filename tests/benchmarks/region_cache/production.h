#ifndef FORGE_TESTS_REGION_CACHE_PRODUCTION_H
#define FORGE_TESTS_REGION_CACHE_PRODUCTION_H

#include "access.h"

#include <forge/process.h>

#include <cstdint>
#include <functional>
#include <span>
#include <vector>

namespace forge::research {
    constexpr uint64_t guestPage = FORGE_RT_GUEST_PAGE_SIZE;

    // The research artifact is a v6 image with section protections. Rows 0 and 1 abut, pages
    // 2 and 3 are an unmapped hole inside the image, and the write row exercises realization.
    constexpr uint64_t imageBase = 0x10000000;
    constexpr uint64_t imageRow0 = imageBase;
    constexpr uint64_t imageRow1 = imageBase + guestPage;
    constexpr uint64_t imageWriteRow = imageBase + 4 * guestPage;
    constexpr uint64_t imageWriteRowSize = uint64_t{32} * 1024;

    // The production managed scalar path: the actual runtime resolver followed by the caller's
    // load or store. Failures are read from the execution view's tagged result, which is then
    // restored so the harness can continue inside the same managed execution.
    class ProductionAccess {
      public:
        explicit ProductionAccess(forge_rt_execution &execution)
            : execution(execution), pending(execution.result) {}

        uint8_t *resolve(uint64_t address, uint32_t width, uint32_t access) {
            auto *bytes = static_cast<uint8_t *>(
                forge_rt_resolve_process_scalar(&execution, address, width, access));

            if (!bytes) {
                capture(access);
            }

            return bytes;
        }

        Failure failure() const { return lastFailure; }

      private:
        void capture(uint32_t access);

        forge_rt_execution &execution;
        forge_rt_process_result pending;
        Failure lastFailure{};
    };

    // Guest services the harness uses to build and mutate production mappings. Every call
    // happens inside the managed execution on the guest thread. Failures throw.
    class ManagedServices {
      public:
        explicit ManagedServices(forge_rt_execution &execution);

        uint64_t allocate(uint64_t size);
        void release(uint64_t address);
        // The native start of a mapped guest byte, borrowed for this managed execution.
        uint8_t *native(uint64_t address);
        void write(uint64_t address, std::span<const uint8_t> bytes);
        std::vector<uint8_t> read(uint64_t address, uint64_t size);
        // VirtualProtect of whole guest pages to PAGE_READONLY or PAGE_READWRITE.
        void protect(uint64_t address, uint64_t size, bool writable);

      private:
        forge_rt_execution &execution;
        forge_rt_invocation_token invocation = 0;
    };

    using ManagedJob = std::function<int(forge_rt_execution &)>;

    // Create a fresh process, register the research artifact and run job as its entry.
    // Returns the job's result. Exceptions inside the job are reported and return 1.
    int runManaged(const ManagedJob &job);
} // namespace forge::research

#endif
