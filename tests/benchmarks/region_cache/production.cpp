#include "production.h"

#include <forge/msvcrt_process.h>

#include <cstdio>
#include <exception>
#include <memory>
#include <stdexcept>
#include <string>

namespace forge::research {
    namespace {
        constexpr uint32_t pageReadOnly = 2;
        constexpr uint32_t pageReadWrite = 4;
        // The managed stack is mapped during the run. Its home area holds VirtualProtect's
        // old-protection output, away from every traced guest range.
        constexpr uint64_t protectionOutput = FORGE_RT_STACK_BASE + 128;

        void require(forge_rt_status status, const char *operation) {
            if (status != FORGE_RT_OK) {
                throw std::runtime_error(std::string(operation) + " failed with status " +
                                         std::to_string(status));
            }
        }

        const ManagedJob *activeJob = nullptr;
        int jobResult = 1;

        void researchEntry(forge_rt_execution *execution) {
            try {
                jobResult = (*activeJob)(*execution);
            } catch (const std::exception &error) {
                std::fprintf(stderr, "region cache harness: %s\n", error.what());
                jobResult = 1;
            }

            execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 0, {}, 0};
        }

        constexpr uint32_t rw = FORGE_RT_READ | FORGE_RT_WRITE;
        constexpr uint64_t imageSize = 16 * guestPage;
        constexpr forge_rt_backing backings[]{{2 * guestPage, nullptr, nullptr, 0},
                                              {imageWriteRowSize, nullptr, nullptr, 0}};
        constexpr forge_rt_region_template rows[]{
            {imageRow0, guestPage, 0, 0, rw},
            {imageRow1, guestPage, 0, guestPage, rw},
            {imageWriteRow, imageWriteRowSize, 1, 0, rw},
        };
        constexpr forge_rt_section_protection section{0, static_cast<uint32_t>(imageSize), rw};

        forge_rt_protection_artifact researchArtifact() {
            const forge_rt_artifact descriptor{FORGE_RT_PROTECTION_ARTIFACT_VERSION,
                                               imageBase,
                                               imageSize,
                                               0,
                                               0,
                                               backings,
                                               std::size(backings),
                                               rows,
                                               std::size(rows),
                                               nullptr,
                                               0,
                                               researchEntry};
            return {{{{{descriptor, "region-cache.exe"}, nullptr, 0}, nullptr, 0}, 3}, &section, 1};
        }
    } // namespace

    void ProductionAccess::capture(uint32_t access) {
        const auto result = execution.result;
        execution.result = pending;

        if (result.kind == FORGE_RT_EXECUTION_FAULT && result.fault == FORGE_RT_FAULT_MEMORY &&
            result.memory.access == access) {
            lastFailure = fault(result.memory.address, result.memory.reason);
        } else if (result.kind == FORGE_RT_UNSUPPORTED && result.status == FORGE_RT_OK) {
            lastFailure = unsupported();
        } else {
            lastFailure = {Status::RuntimeFailure, result.kind, result.status};
        }
    }

    ManagedServices::ManagedServices(forge_rt_execution &execution) : execution(execution) {
        require(forge_rt_current_invocation(execution.instance, execution.thread, &invocation),
                "current invocation");
    }

    uint64_t ManagedServices::allocate(uint64_t size) {
        uint64_t address = 0;
        require(forge_rt_msvcrt_malloc(execution.instance, execution.thread, size, &address),
                "malloc");

        if (!address) {
            throw std::runtime_error("malloc exhausted the guest heap");
        }

        return address;
    }

    void ManagedServices::release(uint64_t address) {
        require(forge_rt_msvcrt_free(execution.instance, execution.thread, address), "free");
    }

    uint8_t *ManagedServices::native(uint64_t address) {
        const auto saved = execution.result;
        auto *bytes = static_cast<uint8_t *>(
            forge_rt_resolve_process_scalar(&execution, address, 1, FORGE_RT_READ));
        execution.result = saved;

        if (!bytes) {
            throw std::runtime_error("native start of a mapped guest byte is unavailable");
        }

        return bytes;
    }

    void ManagedServices::write(uint64_t address, std::span<const uint8_t> bytes) {
        forge_rt_memory_fault fault{};
        require(forge_rt_write_guest(execution.instance, execution.thread, invocation, address,
                                     bytes.size(), bytes.data(), bytes.size(), &fault),
                "write guest");
    }

    std::vector<uint8_t> ManagedServices::read(uint64_t address, uint64_t size) {
        std::vector<uint8_t> bytes(size);
        forge_rt_memory_fault fault{};
        require(forge_rt_read_guest(execution.instance, execution.thread, invocation, address, size,
                                    bytes.data(), bytes.size(), &fault),
                "read guest");
        return bytes;
    }

    void ManagedServices::protect(uint64_t address, uint64_t size, bool writable) {
        int32_t succeeded = 0;
        forge_rt_memory_fault fault{};
        require(forge_rt_virtual_protect(execution.instance, execution.thread, address, size,
                                         writable ? pageReadWrite : pageReadOnly, protectionOutput,
                                         &succeeded, &fault),
                "VirtualProtect");

        if (succeeded != 1) {
            throw std::runtime_error("VirtualProtect reported failure");
        }
    }

    int runManaged(const ManagedJob &job) {
        forge_rt_process *raw = nullptr;
        require(forge_rt_process_create(FORGE_RT_ABI_VERSION, &raw), "process create");
        const std::unique_ptr<forge_rt_process, decltype(&forge_rt_process_destroy)> process(
            raw, forge_rt_process_destroy);
        const auto artifact = researchArtifact();
        require(forge_rt_process_register(process.get(), &artifact.pe.functions.crt.named.artifact),
                "process register");

        activeJob = &job;
        jobResult = 1;
        forge_rt_process_result result{};
        const auto status = forge_rt_process_run(process.get(), nullptr, &result);
        activeJob = nullptr;
        require(status, "process run");

        if (result.kind != FORGE_RT_RETURNED) {
            throw std::runtime_error("managed execution did not return");
        }

        return jobResult;
    }
} // namespace forge::research
