// Direct managed adapter observations for the frozen legacy MSVCRT corpus.
// Only inputs are compiled into this driver. Python owns the independent comparison.
#include <forge/msvcrt_process.h>
#include <forge/process.h>

#include <array>
#include <cstdio>
#include <cstdlib>
#include <memory>

namespace {
    struct Case {
        uint8_t left[16], right[16], first, second, alias, readonly;
    };

#include "corpus.h"

    constexpr uint64_t base = 0x140000000;
    constexpr uint64_t left = base + 4096 - 16, right = left + 8192;

    void require(bool ok) {
        if (!ok) {
            std::abort();
        }
    }

    template <class Value> void emit(const Value &value) {
        require(std::fwrite(&value, sizeof(value), 1, stdout) == 1);
    }

    void observe(forge_rt_execution *execution) {
        const auto index = static_cast<uint32_t>(execution->rcx);
        const auto &test = corpus[index];
        const auto other = test.alias ? left : right;
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        forge_rt_invocation_token token = 0;
        uint64_t cell = 0;
        require(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
        require(forge_rt_msvcrt_errno(instance, thread, &cell) == FORGE_RT_OK);

        forge_rt_memory_fault detail{};
        int32_t error = 71 + static_cast<int32_t>(index % 11);
        require(forge_rt_write_guest(instance, thread, token, cell, 4, &error, 4, &detail) ==
                FORGE_RT_OK);
        require(forge_rt_set_last_error(instance, thread, 0x43210000 + index) == FORGE_RT_OK);
        const auto snapshot = [&] {
            uint32_t last = 0;
            require(forge_rt_get_last_error(instance, thread, &last) == FORGE_RT_OK);
            require(forge_rt_read_guest(instance, thread, token, cell, 4, &error, 4, &detail) ==
                    FORGE_RT_OK);
            emit(last);
            emit(error);
            for (const auto address : {left, other}) {
                std::array<uint8_t, 16> bytes{};
                require(forge_rt_read_guest(instance, thread, token, address, bytes.size(),
                                            bytes.data(), bytes.size(), &detail) == FORGE_RT_OK);
                emit(bytes);
            }
        };

        emit(index);
        snapshot();
        int32_t result = -987;
        forge_rt_memory_fault fault{31, 32, 33};
        const auto status =
            forge_rt_msvcrt_stricmp(instance, thread, test.first == 255 ? 0 : left + test.first,
                                    test.second == 255 ? 0 : other + test.second, &result, &fault);
        emit(status);
        emit(result);
        emit(fault.address);
        emit(fault.access);
        emit(fault.reason);
        snapshot();
        // The host observer returns even on bridge failure so it can inspect private outputs.
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, index, {}, 0};
    }

    void run(unsigned index) {
        const auto &test = corpus[index];
        const auto access = test.readonly ? FORGE_RT_READ : FORGE_RT_READ | FORGE_RT_WRITE;
        const forge_rt_fragment data[]{{0, 16, test.left}, {16, 16, test.right}};
        const forge_rt_backing backing{32, nullptr, data, 2};
        const forge_rt_region_template rows[]{{left, 16, 0, 0, access}, {right, 16, 0, 16, access}};
        const forge_rt_import imports[]{{"msvcrt.dll", "_stricmp"}, {"msvcrt.dll", "_errno"}};
        const forge_rt_artifact artifact{FORGE_RT_ARTIFACT_VERSION,
                                         base,
                                         16384,
                                         0,
                                         0,
                                         &backing,
                                         1,
                                         rows,
                                         2,
                                         imports,
                                         2,
                                         observe};

        forge_rt_process *raw = nullptr;
        require(forge_rt_process_create(FORGE_RT_ABI_VERSION, &raw) == FORGE_RT_OK);
        const std::unique_ptr<forge_rt_process, decltype(&forge_rt_process_destroy)> process(
            raw, forge_rt_process_destroy);
        require(forge_rt_process_register(raw, &artifact) == FORGE_RT_OK);
        const forge_rt_entry_inputs inputs{index, 0};
        forge_rt_process_result result{};
        require(forge_rt_process_run(raw, &inputs, &result) == FORGE_RT_OK &&
                result.kind == FORGE_RT_RETURNED && result.value == index);
        require(forge_rt_process_close(raw) == FORGE_RT_OK);
    }
} // namespace

int main() {
    for (unsigned group = 0; group < HANDLER; ++group) {
        if (group == 2) {
            continue; // English .1252 has no native admission.
        }

        emit(group);
        for (auto index = spans[group][0]; index < spans[group][1]; ++index) {
            run(index);
        }
    }

    return std::fflush(stdout) == 0 ? 0 : 1;
}
