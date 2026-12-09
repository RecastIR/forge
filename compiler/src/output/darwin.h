#pragma once

#include "output/executable.h"

#include <cstdint>
#include <filesystem>
#include <optional>
#include <span>
#include <string>

namespace forge {
    class ResolvedTarget;

    namespace darwin {
        enum class Product : uint8_t { Object, Executable };
        enum class ArchiveRole : uint8_t { Runtime, Startup };

        struct ProductObservation {
            uint32_t minimumDeployment;
            std::optional<uint64_t> textBytes;
        };

        ProductObservation verifyProduct(const std::filesystem::path &path, Product product,
                                         bool measureText);
        ProductObservation verifyObject(const std::filesystem::path &path,
                                        const ResolvedTarget &target, bool measureText);
        uint32_t validateArchive(const std::filesystem::path &path, ArchiveRole role,
                                 std::span<const std::string> linkFlags = {});
        void validateLinker(const ExecutableToolchain &tools);
        std::filesystem::path linkExecutable(const std::filesystem::path &object,
                                             const ExecutableToolchain &tools,
                                             uint32_t requiredDeployment,
                                             CompilationProfile *profile);
    } // namespace darwin
} // namespace forge
