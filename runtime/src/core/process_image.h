#pragma once

#include "forge/process.h"
#include "instance.h"
#include "page_protection.h"

#include <array>

namespace forge::runtime {
    // The commit ceiling of a managed occurrence, in guest bytes. It is an enforcement parameter,
    // not a Windows commit limit. A version 6 image with sections and every version 7 or 8 image
    // commits less than 2^33 + 4 KiB, because rows lie in headers or in sections whose RVA and
    // size are 32-bit. The CRT heap budget stays below 64 MiB, the CRT streams below 13 KiB and
    // the primary stack is 4 KiB. The command-line, environment and startup-string limits bound
    // process parameters to 2,326,633 bytes. Such an occurrence commits less than 8.07 GiB.
    // Aliasing rows of a version 1 to 5 image and a sectionless version 6 image have no bound
    // below the ceiling.
    inline constexpr uint64_t processCommitLimit = uint64_t{1} << 34U;

    template <typename T> std::span<const T> tableRows(const T *table, uint64_t count) {
        return {table, static_cast<size_t>(count)};
    }

    struct WritableBacking {
        std::vector<uint8_t> bytes;
        uint64_t claim = 0;
    };

    struct ExecutionContext {
        ExecutionContext();
        ExecutionContext(const ExecutionContext &) = delete;
        ExecutionContext &operator=(const ExecutionContext &) = delete;

        std::array<uint8_t, FORGE_RT_STACK_SIZE> bytes{}, marks{};
        forge_rt_stack stack{FORGE_RT_STACK_BASE, FORGE_RT_STACK_SIZE, bytes.data(), marks.data(),
                             FORGE_RT_ENTRY_RSP};
        forge_rt_thread_token thread = 0;
        forge_rt_execution view{};
    };

    // The managed occurrence constructs this image in place. Published descriptors and
    // the execution view borrow its backing, primary stack and instance at stable addresses.
    struct ProcessImage {
        // The commit ceiling applies before the occurrence's first publication.
        explicit ProcessImage(const forge_rt_artifact &artifact) : artifact(artifact) {
            instance.addressSpace.setCommitLimit(processCommitLimit);
        }

        forge_rt_status prepare();
        forge_rt_status reserveImportAddresses(uint64_t size, uint64_t alignment);
        forge_rt_status reservePrimaryStackSlot();
        forge_rt_process_result run() noexcept;
        // Retire every record and owned native mapping. A mapping that the host refuses to
        // return is abandoned and reported as an internal error. A repeated call finds nothing.
        [[nodiscard]] forge_rt_status retire() noexcept;

        const forge_rt_artifact &artifact;
        std::vector<WritableBacking> backings;
        forge_rt_image functionAddresses{};
        ExecutionContext execution;
        forge_rt_instance instance;

      private:
        std::vector<forge_rt_image_region> regions;
        forge_rt_image image{};
        // Immutable artifact facts. The published allocation borrows them until retirement.
        ImagePageFacts facts;
        forge_rt_status bindRegions();
    };

    forge_rt_status checkArtifact(const forge_rt_artifact &artifact);
} // namespace forge::runtime
