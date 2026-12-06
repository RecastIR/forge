#include "../research/json_line.h"
#include "candidates.h"
#include "timing.h"
#include "verify.h"

#include <pthread/qos.h>
#include <unistd.h>

#include <cstdio>
#include <exception>
#include <string>
#include <string_view>
#include <vector>

// MEM.1b.1 research harness. Correctness and timing are separate modes. Timing never decides
// correctness, and the orchestrator refuses to time a build whose verification failed.
namespace {
    constexpr const char *usage =
        "usage: region_cache_bench --verify\n"
        "       region_cache_bench --list-cases\n"
        "       region_cache_bench --time <case> --process <k> [--samples <n>]\n"
        "       region_cache_bench --stats <case>\n";

    void emitBuild(bool qosApplied) {
        using forge::research::JsonLine;
        JsonLine()
            .string("type", "build")
            .flag("statsBuild", forge::research::statsBuild)
            .count("hostPageSize", static_cast<uint64_t>(sysconf(_SC_PAGESIZE)))
            .string("qos", qosApplied ? "user-interactive" : "default")
            .emit();
    }

    uint32_t parseCount(std::string_view text) {
        const auto value = std::stoul(std::string(text));

        if (value > UINT32_MAX) {
            throw std::out_of_range("count");
        }

        return static_cast<uint32_t>(value);
    }

    const forge::research::CaseSpec &requireCase(std::string_view id) {
        const auto *spec = forge::research::findCase(id);

        if (!spec) {
            throw std::invalid_argument("unknown case " + std::string(id));
        }

        return *spec;
    }

    int timeCommand(const std::vector<std::string_view> &args) {
        uint32_t process = 0;
        uint32_t samples = 9;
        std::string_view id;

        for (size_t i = 1; i + 1 < args.size(); i += 2) {
            if (args[i] == "--time") {
                id = args[i + 1];
            } else if (args[i] == "--process") {
                process = parseCount(args[i + 1]);
            } else if (args[i] == "--samples") {
                samples = parseCount(args[i + 1]);
            } else {
                throw std::invalid_argument("unexpected argument");
            }
        }

        return forge::research::timeCase(requireCase(id), process, samples) ? 0 : 1;
    }
} // namespace

int main(int argc, char **argv) try {
    // QoS favors performance cores. macOS offers no exact core pinning, so this is recorded,
    // not claimed as a guarantee.
    const bool qosApplied = pthread_set_qos_class_self_np(QOS_CLASS_USER_INTERACTIVE, 0) == 0;
    const std::vector<std::string_view> args(argv, argv + argc);

    if (args.size() < 2) {
        std::fputs(usage, stderr);
        return 2;
    }

    emitBuild(qosApplied);

    if (args[1] == "--verify" && args.size() == 2) {
        const bool traces = forge::research::runVerification();
        const bool counters = forge::research::runCounterScenarios();
        return traces && counters ? 0 : 1;
    }

    if (args[1] == "--list-cases" && args.size() == 2) {
        forge::research::listCases();
        return 0;
    }

    if (args[1] == "--stats" && args.size() == 3) {
        return forge::research::collectStats(requireCase(args[2])) ? 0 : 1;
    }

    if (args[1] == "--time" && args.size() % 2 == 1) {
        return timeCommand(args);
    }

    std::fputs(usage, stderr);
    return 2;
} catch (const std::exception &error) {
    std::fprintf(stderr, "region_cache_bench: %s\n", error.what());
    return 1;
}
