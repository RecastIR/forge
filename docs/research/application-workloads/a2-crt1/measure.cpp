// Direct managed calls on the same checked mappings, with untimed setup.
#include <forge/process.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <memory>

namespace {
    constexpr uint64_t base = 0x140000000;
    constexpr uint64_t stride = 4097;

    void require(bool ok) {
        if (!ok) {
            std::abort();
        }
    }

    int64_t cpu() {
        timespec stamp{};
        require(clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &stamp) == 0);
        return stamp.tv_sec * 1000000000LL + stamp.tv_nsec;
    }

    void measure(forge_rt_execution *execution) {
        using namespace std::chrono;
        const auto length = execution->rcx;
        const auto decision = execution->rdx;
        const bool equal = decision == length;
        const unsigned calls = 65536 / (decision + 1);
        const char *mismatch = decision ? "late" : "early";
        const char *shape = equal ? "equal" : mismatch;
        for (unsigned round = 0; round <= 9; ++round) {
            for (unsigned position = 0; position < 2; ++position) {
                const bool folded = (position + round) % 2;
                const auto compare = folded ? forge_rt_msvcrt_stricmp : forge_rt_msvcrt_strcmp;
                const int32_t difference = folded ? -25 : -1;
                const int32_t expected = equal ? 0 : difference;
                forge_rt_memory_fault fault{};
                const auto start = steady_clock::now();
                const auto before = cpu();
                for (unsigned i = 0; i < calls; ++i) {
                    int32_t result = 42;
                    require(compare(execution->instance, execution->thread, base, base + stride,
                                    &result, &fault) == FORGE_RT_OK &&
                            result == expected);
                }

                const auto used = cpu() - before;
                const auto elapsed = duration_cast<nanoseconds>(steady_clock::now() - start);
                if (round) {
                    std::printf("%llu,%s,%u,%s,%u,%lld,%lld\n", length, shape, round,
                                folded ? "_stricmp" : "strcmp", calls, elapsed.count(), used);
                }
            }
        }

        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
    }

    void trial(uint64_t length, uint64_t decision) {
        std::array<uint8_t, 2 * stride> bytes{};
        for (const auto start : {uint64_t{0}, stride}) {
            std::fill_n(bytes.data() + start, length, 'a');
        }

        if (decision < length) {
            bytes[stride + decision] = 'z';
        }

        const forge_rt_fragment data{0, bytes.size(), bytes.data()};
        const forge_rt_backing backing{bytes.size(), nullptr, &data, 1};
        const forge_rt_region_template row{base, bytes.size(), 0, 0, FORGE_RT_READ};
        const forge_rt_import services[]{{"msvcrt.dll", "strcmp"}, {"msvcrt.dll", "_stricmp"}};
        const forge_rt_artifact artifact{FORGE_RT_ARTIFACT_VERSION,
                                         base,
                                         16384,
                                         0,
                                         0,
                                         &backing,
                                         1,
                                         &row,
                                         1,
                                         services,
                                         2,
                                         measure};
        forge_rt_process *raw = nullptr;
        require(forge_rt_process_create(FORGE_RT_ABI_VERSION, &raw) == FORGE_RT_OK);
        const std::unique_ptr<forge_rt_process, decltype(&forge_rt_process_destroy)> process(
            raw, forge_rt_process_destroy);
        require(forge_rt_process_register(raw, &artifact) == FORGE_RT_OK);
        const forge_rt_entry_inputs inputs{length, decision};
        forge_rt_process_result result{};
        require(forge_rt_process_run(raw, &inputs, &result) == FORGE_RT_OK &&
                result.kind == FORGE_RT_RETURNED && result.value == 42);
        require(forge_rt_process_close(raw) == FORGE_RT_OK);
    }
} // namespace

int main() {
    std::puts("bytes,case,round,service,calls,wall_ns,cpu_ns");
    for (const unsigned length : {4, 16, 64, 256, 4096}) {
        for (const unsigned decision : {0u, length - 1, length}) {
            trial(length, decision);
        }
    }
}
