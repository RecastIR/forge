#pragma once

#include "forge/process.h"

#include <span>
#include <string>
#include <string_view>
#include <vector>

namespace forge::runtime {
    struct CrtImports {
        std::span<const forge_rt_data_import> data;
        bool mainArgs;

        bool hasData(uint32_t kind) const;

        bool needsEnvironment() const { return mainArgs || hasData(FORGE_RT_CRT_INITENV); }
    };

    struct CrtParameters {
        void initialize(CrtImports imports, std::string_view command,
                        std::span<const std::string_view> environment);
        void relocate(uint64_t base);
        uint64_t dataAddress(uint32_t kind) const;
        forge_rt_status copyArguments(forge_rt_instance &owner, uint64_t &address) const;

        int32_t count() const { return static_cast<int32_t>(arguments.size()); }

        std::vector<uint8_t> bytes;
        uint64_t claim = 0;

      private:
        std::vector<std::string> arguments;
        uint64_t base = 0;
        bool hasArgv = false;
        std::vector<size_t> fixups;
        void bind(size_t offset, size_t target);
        size_t appendString(std::string_view text);
        size_t appendVector(std::span<const std::string_view> strings);
    };
} // namespace forge::runtime
