#pragma once

#include "crt/crt_parameters.h"
#include "crt/standard_streams.h"
#include "win32/process_parameters.h"
#include "win32/standard_handles.h"

#include <array>
#include <bitset>
#include <map>
#include <memory>
#include <optional>
#include <vector>

namespace forge::runtime {
    struct TerminationRegistry {
        struct Handler {
            uint64_t site, target;
        };

        static constexpr size_t limit = 4096;
        static constexpr unsigned maxDepth = 16;
        unsigned depth = 0;
        size_t dispatched = 0;
        bool completed = false;
        std::vector<Handler> entries;

        bool append(Handler handler) noexcept;
    };

    struct CrtApplicationType {
        static constexpr int32_t console = 1, gui = 2;
        enum class Origin { Default, PeSubsystem, Setter };
        int32_t value = 0;
        Origin origin = Origin::Default;

        bool usesConsole() const noexcept { return origin == Origin::Default || value == console; }

        void initialize(const forge_rt_artifact &artifact,
                        std::span<const forge_rt_image_region> rows) noexcept;
    };

    struct CriticalSection {
        static constexpr size_t objectLimit = 4096;
        static constexpr uint32_t maxDepth = INT32_MAX;
        forge_rt_thread_token owner = 0;
        uint32_t depth = 0;
    };

    struct DynamicTls {
        static constexpr uint32_t baseSlots = 64, indexLimit = 1088;
        using Expansion = std::array<uint64_t, indexLimit - baseSlots>;

        struct ThreadValues {
            std::array<uint64_t, baseSlots> base{};
            std::unique_ptr<Expansion> expansion;

            uint64_t read(uint32_t index) const noexcept;
            // Mutations require an in-range index and prepared backing.
            uint64_t &slot(uint32_t index) noexcept;
            void prepare(uint32_t index);
        };

        std::bitset<indexLimit> allocated;
        // Selected only after validating the managed primary guest-thread token.
        ThreadValues primary;
    };

    // Owned at a stable address by the managed occurrence. Its core reservations borrow
    // the combined parameter mapping until registration rollback or process close.
    struct WindowsProcessState {
        ProcessParameters parameters;
        std::optional<StandardHandles> standardHandles;
        uint64_t topLevelExceptionFilter = 0;
        std::map<uint64_t, CriticalSection> criticalSections;
        DynamicTls tls;

        std::optional<CrtParameters> crt;
        std::unique_ptr<CrtStandardStreams> streams;
        CrtApplicationType appType;
        // Opaque guest VA from __setusermatherr. Zero means no handler. Nothing calls it;
        // it is released with the occurrence.
        uint64_t mathErrorHandler = 0;
        int32_t crtErrno = 0;
        size_t heapUsage = 0;
        TerminationRegistry termination;

        static constexpr size_t errnoRow = 2, narrowCommandRow = 3, wideCommandRow = 4;
        std::array<forge_rt_image_region, 6 + StartupInfo::maxRows> rows{};
        forge_rt_image mapping{};

        forge_rt_status initializeParameters(forge_rt_instance &instance,
                                             const forge_rt_artifact &artifact,
                                             const forge_rt_process_startup &startup,
                                             bool osCommandLine, CrtImports imports);

      private:
        forge_rt_status mapParameters(forge_rt_instance &instance,
                                      const forge_rt_artifact &artifact, bool osCommandLine,
                                      size_t startupPayloadSize);
    };
} // namespace forge::runtime
