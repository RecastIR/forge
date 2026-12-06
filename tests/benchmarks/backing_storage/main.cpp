#include "../research/json_line.h"
#include "candidates.h"
#include "host_memory.h"
#include "measure.h"
#include "verify.h"
#include "workloads.h"

#include <pthread/qos.h>

#include <cstdio>
#include <exception>
#include <map>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

#if defined(__has_feature)
#if __has_feature(address_sanitizer)
#define FORGE_RESEARCH_ASAN 1
#endif
#endif

// MEM.1b.2 research harness. Correctness, timing and resource observation are separate modes.
// Timing never decides correctness, and the orchestrator refuses to measure a build whose
// verification failed.
namespace {
    using forge::research::JsonLine;

    constexpr const char *usage =
        "usage: backing_storage_bench --verify\n"
        "       backing_storage_bench --list-cases\n"
        "       backing_storage_bench --time <case> --candidate <name> --process <k> "
        "[--samples <n>]\n"
        "       backing_storage_bench --observe <case> --candidate <name>\n"
        "       backing_storage_bench --reclaim <mode> --scenario <full|interior>\n";

    void emitBuild(bool qosApplied) {
#ifdef FORGE_RESEARCH_ASAN
        constexpr bool sanitized = true;
#else
        constexpr bool sanitized = false;
#endif
        JsonLine()
            .string("type", "build")
            .count("hostPageSize", forge::research::Host().pageSize())
            .count("guestPageSize", forge::research::guestPage)
            .flag("addressSanitizer", sanitized)
            .string("qos", qosApplied ? "user-interactive" : "default")
            .emit();
    }

    using Options = std::map<std::string_view, std::string_view>;

    // Every argument is a flag followed by its value.
    Options parseOptions(const std::vector<std::string_view> &args) {
        Options options;

        if (args.size() % 2 != 1) {
            throw std::invalid_argument("every option needs a value");
        }

        for (size_t index = 1; index < args.size(); index += 2) {
            options[args[index]] = args[index + 1];
        }

        return options;
    }

    std::string_view require(const Options &options, std::string_view name) {
        const auto option = options.find(name);

        if (option == options.end()) {
            throw std::invalid_argument("missing " + std::string(name));
        }

        return option->second;
    }

    uint32_t count(const Options &options, std::string_view name, uint32_t fallback) {
        const auto option = options.find(name);

        if (option == options.end()) {
            return fallback;
        }

        const unsigned long value = std::stoul(std::string(option->second));

        if (value > UINT32_MAX) {
            throw std::out_of_range("count");
        }

        return static_cast<uint32_t>(value);
    }

    const forge::research::CaseSpec &requireCase(std::string_view id) {
        const auto *spec = forge::research::findCase(id);

        if (spec == nullptr) {
            throw std::invalid_argument("unknown case " + std::string(id));
        }

        return *spec;
    }

    const forge::research::CandidateSpec &requireCandidate(const forge::research::CaseSpec &spec,
                                                           std::string_view name) {
        const auto *candidate = forge::research::findCandidate(name);

        if (candidate == nullptr) {
            throw std::invalid_argument("unknown candidate " + std::string(name));
        }

        if (!forge::research::runsCase(spec, candidate->eager)) {
            throw std::invalid_argument(std::string(name) + " does not run " +
                                        std::string(spec.id));
        }

        return *candidate;
    }

    int runMode(const Options &options) {
        if (options.count("--time") != 0) {
            const auto &spec = requireCase(require(options, "--time"));
            const auto &candidate = requireCandidate(spec, require(options, "--candidate"));
            forge::research::timeCase(spec, candidate, count(options, "--process", 0),
                                      count(options, "--samples", 9));
            return 0;
        }

        if (options.count("--observe") != 0) {
            const auto &spec = requireCase(require(options, "--observe"));
            forge::research::observeCase(spec,
                                         requireCandidate(spec, require(options, "--candidate")));
            return 0;
        }

        if (options.count("--reclaim") != 0) {
            const auto mode = forge::research::reclaimNamed(require(options, "--reclaim"));
            const std::string_view scenario = require(options, "--scenario");

            if (!mode || (scenario != "full" && scenario != "interior")) {
                throw std::invalid_argument("unknown reclamation mode or scenario");
            }

            forge::research::observeReclamation(*mode, scenario == "interior");
            return 0;
        }

        std::fputs(usage, stderr);
        return 2;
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
        return forge::research::runVerification() ? 0 : 1;
    }

    if (args[1] == "--list-cases" && args.size() == 2) {
        forge::research::listCases();
        return 0;
    }

    return runMode(parseOptions(args));
} catch (const std::exception &error) {
    std::fprintf(stderr, "backing_storage_bench: %s\n", error.what());
    return 1;
}
