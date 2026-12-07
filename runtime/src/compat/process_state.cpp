#include "process_state.h"

#include "../core/instance.h"

#include <algorithm>
#include <bit>

namespace forge::runtime {
    namespace {
        // Each parameter row lends one whole Windows-state object.
        template <typename T, size_t Extent>
        BackingSource stateObject(std::span<T, Extent> storage, uint64_t *claim) {
            return BackingSource::of(storage, BackingKind::AnonymousPrivate,
                                     StorageOwner::Occurrence, claim);
        }

        // Publish the mapping. Row i lends the whole object of source i.
        template <size_t Capacity>
        forge_rt_status publishParameters(forge_rt_instance &instance,
                                          const forge_rt_image &mapping,
                                          const std::array<BackingSource, Capacity> &sources) {
            const auto rowCount = static_cast<size_t>(mapping.count);
            std::array<RowPlacement, Capacity> placements{};

            for (size_t i = 0; i < rowCount; ++i) {
                placements[i] = {i, 0};
            }

            const BackingLayout layout{std::span(sources).first(rowCount),
                                       std::span(placements).first(rowCount)};
            return registerImage(&instance, {mapping, AllocationKind::ProcessParameters,
                                             AllocationOwner::Occurrence, ReleaseRule::Retirement,
                                             nullptr, layout});
        }
    } // namespace

    forge_rt_status WindowsProcessState::initializeParameters(
        forge_rt_instance &instance, const forge_rt_artifact &artifact,
        const forge_rt_process_startup &startup, bool osCommandLine, CrtImports imports) {
        if (osCommandLine || imports.mainArgs || imports.hasData(FORGE_RT_CRT_ACMDLN)) {
            const auto result = parameters.buildCommandLine(artifact, startup);

            if (result != FORGE_RT_OK) {
                return result;
            }
        }

        if (osCommandLine) {
            static_assert(std::endian::native == std::endian::little && sizeof(char16_t) == 2);
            parameters.wide.assign(parameters.narrow.begin(), parameters.narrow.end());
        }

        if (imports.mainArgs || !imports.data.empty()) {
            const auto status = crt.emplace().initialize(imports, parameters.narrow, startup);

            if (status != FORGE_RT_OK) {
                return status;
            }
        }

        size_t payloadSize = 0;
        const auto prepared = parameters.startupInfo.prepare(
            standardHandles ? &*standardHandles : nullptr, payloadSize);

        if (prepared != FORGE_RT_OK) {
            return prepared;
        }

        return mapParameters(instance, artifact, osCommandLine, payloadSize);
    }

    forge_rt_status WindowsProcessState::mapParameters(forge_rt_instance &instance,
                                                       const forge_rt_artifact &artifact,
                                                       bool osCommandLine, size_t payloadSize) {
        // Keep all unimplemented TEB fields in a reserved hole. The CRT data and
        // strings live beyond the TEB, not at unimplemented Windows structure offsets.
        constexpr uint64_t parameterOffset = 65536;
        constexpr uint64_t stringOffset = parameterOffset + sizeof(crtErrno);
        const auto narrowSize = parameters.narrow.size() + 1;
        const auto wideSize = (parameters.wide.size() + 1) * sizeof(char16_t);
        const auto wideOffset = (narrowSize + 1) & ~size_t{1};
        const auto stringEnd = stringOffset + (osCommandLine ? wideOffset + wideSize : 0);
        const auto crtOffset = (stringEnd + 7) & ~uint64_t{7};
        const auto parameterEnd = crt ? crtOffset + crt->bytes.size() : stringEnd;

        const auto payloadOffset = (parameterEnd + 1) & ~uint64_t{1};
        const auto size = payloadSize ? payloadOffset + payloadSize : parameterEnd;
        // The image and the primary stack are planning inputs here, not allocations.
        std::array<PlannedRange, 2> occupied{
            {{artifact.base, artifact.size}, {FORGE_RT_STACK_BASE, FORGE_RT_STACK_SIZE}}};
        std::ranges::sort(occupied, {}, &PlannedRange::base);
        const auto base = findGuestAllocation(occupied, size, parameterOffset);

        if (!base) {
            return FORGE_RT_MAPPING_CONFLICT;
        }

        // The three TIB and errno cells share one claim word but remain three backings.
        std::array<BackingSource, std::tuple_size_v<decltype(rows)>> sources{};

        // Only implemented NT_TIB fields occupy rows. A guest may write its own TIB.
        constexpr auto permissions = FORGE_RT_READ | FORGE_RT_WRITE;
        parameters.self = base;
        sources[0] = stateObject(std::span(parameters.stackBounds), &parameters.tibClaim);
        rows[0] = {base + 8, sizeof(parameters.stackBounds), parameters.stackBounds.data(),
                   permissions, &parameters.tibClaim};
        sources[1] = stateObject(std::span(&parameters.self, 1), &parameters.tibClaim);
        rows[1] = {base + 0x30, sizeof(parameters.self), &parameters.self, permissions,
                   &parameters.tibClaim};

        sources[errnoRow] = stateObject(std::span(&crtErrno, 1), &parameters.tibClaim);
        rows[errnoRow] = {base + parameterOffset, sizeof(crtErrno), &crtErrno, permissions,
                          &parameters.tibClaim};

        if (osCommandLine) {
            const auto stringBase = base + stringOffset;
            sources[narrowCommandRow] =
                stateObject(std::span(parameters.narrow.c_str(), narrowSize), nullptr);
            rows[narrowCommandRow] = {stringBase, narrowSize, parameters.narrow.c_str(),
                                      FORGE_RT_READ, nullptr};
            sources[wideCommandRow] = stateObject(
                std::span(parameters.wide.c_str(), parameters.wide.size() + 1), nullptr);
            rows[wideCommandRow] = {stringBase + wideOffset, wideSize, parameters.wide.c_str(),
                                    FORGE_RT_READ, nullptr};
        }

        size_t rowCount = osCommandLine ? wideCommandRow + 1 : errnoRow + 1;

        if (crt) {
            const auto crtBase = base + crtOffset;
            crt->relocate(crtBase);
            sources[rowCount] = stateObject(std::span(crt->bytes), &crt->claim);
            rows[rowCount++] = {crtBase, crt->bytes.size(), crt->bytes.data(), permissions,
                                &crt->claim};
        }

        if (payloadSize) {
            rowCount += parameters.startupInfo.map(
                base + payloadOffset,
                std::span(rows).subspan(rowCount).first<StartupInfo::maxRows>(),
                std::span(sources).subspan(rowCount).first<StartupInfo::maxRows>());
        }

        mapping = {base, size, rows.data(), rowCount};
        return publishParameters(instance, mapping, sources);
    }
} // namespace forge::runtime
