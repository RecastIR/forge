#include "../benchmarks/research/split_mix.h"
#include "runtime_memory_replay.h"

#include <forge/runtime.h>

#include <algorithm>
#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <map>
#include <sstream>

namespace forge::test {
    namespace {
        void require(bool passed, const char *expression, int line) {
            if (!passed) {
                std::fprintf(stderr, "runtime_memory_traces.cpp:%d: %s\n", line, expression);
                std::abort();
            }
        }

#define REQUIRE(...) require((__VA_ARGS__), #__VA_ARGS__, __LINE__)

        constexpr uint32_t r = FORGE_RT_READ, rw = FORGE_RT_READ | FORGE_RT_WRITE;

        std::string readFile(const std::filesystem::path &path) {
            std::ifstream file(path);
            std::ostringstream text;
            text << file.rdbuf();
            return text.str();
        }

        [[noreturn]] void abortWith(const std::string &message) {
            std::fprintf(stderr, "%s\n", message.c_str());
            std::abort();
        }

        // A random, bounded sequence inside the model's domain. Addresses stay in the image or
        // in heap blocks, so no operation writes the Windows state or the stack.
        class Generator {
          public:
            explicit Generator(uint64_t seed) : random(seed), seed(seed) {}

            Trace generate();

          private:
            uint64_t below(uint64_t bound) { return bound ? random.below(bound) : 0; }

            bool chance(unsigned percent) { return below(100) < percent; }

            void image(Trace &trace);
            uint64_t imageOffset(const Trace &trace);
            TraceAddress address(const Trace &trace, uint64_t room);
            TraceOp op(const Trace &trace);
            TraceOp reservationOp(const Trace &trace);

            research::SplitMix random;
            uint64_t seed;
            std::vector<std::pair<std::string, uint64_t>> blocks, reservations;
            unsigned names = 0;
        };

        void Generator::image(Trace &trace) {
            auto &image = trace.image;
            const uint64_t pages = 4 + below(5);
            image.version = chance(50) ? 6 : 7;

            // A version 7 image with a two-page SectionAlignment has a reserved page between
            // its headers and its first section.
            trace.alignment = image.version == 7 && chance(25) ? 2 * modelPage : modelPage;
            const auto unit = trace.alignment;
            image.size = (pages * modelPage + unit - 1) & ~(unit - 1);

            // Sections start at an alignment boundary from the first unit, with optional holes
            // and unaligned sizes whose tails are committed to the page end.
            uint64_t rva = unit;

            while (rva + modelPage <= image.size && image.sections.size() < 3) {
                const auto room = image.size - rva;
                auto size = std::min<uint64_t>(room, (1 + below(2)) * modelPage);

                if (chance(30)) {
                    size -= below(modelPage - 1) + 1;
                }

                image.sections.push_back(
                    {static_cast<uint32_t>(rva), static_cast<uint32_t>(size), chance(75) ? rw : r});
                rva = (rva + size + unit - 1) & ~(unit - 1);

                if (chance(25)) {
                    rva += unit;
                }
            }

            if (image.version == 7) {
                image.sizeOfHeaders = static_cast<uint32_t>(modelPage - below(modelPage / 2));
            }

            const unsigned templates = 1 + static_cast<unsigned>(below(3));

            // The first template can lend the largest section whole.
            uint64_t largest = 0;

            for (const auto &section : image.sections) {
                largest = std::max<uint64_t>(largest, section.size);
            }

            for (unsigned i = 0; i < templates; ++i) {
                const uint64_t size =
                    std::max((1 + below(3)) * modelPage - below(64), i == 0 ? largest : 0);
                const bool immutable = i > 0 && chance(30);
                image.templates.push_back(
                    {size, immutable,
                     std::vector<uint8_t>(size, static_cast<uint8_t>(below(256)))});
            }

            // An optional read-only header row, then rows inside each section.
            const auto row = [&](uint64_t from, uint64_t room, uint32_t ceiling) {
                const auto source = static_cast<uint32_t>(below(templates));
                const auto &backing = image.templates[source];
                const auto size = 1 + below(std::min(room, backing.size));
                const auto offset = below(backing.size - size + 1);
                const bool writable = ceiling == rw && !backing.immutable && chance(80);
                image.rows.push_back({from, size, source, offset, writable ? rw : r});
                return from + size;
            };

            if (chance(30)) {
                const uint64_t limit = image.version == 7 ? image.sizeOfHeaders : modelPage;
                row(below(limit / 2), limit / 2, r);
            }

            for (const auto &section : image.sections) {
                uint64_t from = section.rva;
                const uint64_t end = uint64_t{section.rva} + section.size;
                const unsigned count = static_cast<unsigned>(below(4));

                // Often one row lends the whole section from the first writable template, so
                // its full pages can change protection.
                if (section.attributes == rw && !image.templates[0].immutable &&
                    image.templates[0].size >= section.size && chance(50)) {
                    image.rows.push_back({section.rva, section.size, 0, 0, rw});
                    continue;
                }

                for (unsigned i = 0; i < count && from < end; ++i) {
                    from += chance(50) ? 0 : below(std::min<uint64_t>(end - from, modelPage));

                    if (from >= end) {
                        break;
                    }

                    from = row(from, end - from, section.attributes);
                }
            }
        }

        // An image offset biased toward page, section and row boundaries.
        uint64_t Generator::imageOffset(const Trace &trace) {
            const auto &image = trace.image;
            std::vector<uint64_t> points{0, image.size - 1};

            for (uint64_t page = modelPage; page < image.size; page += modelPage) {
                points.push_back(page);
                points.push_back(page - 1);
            }

            for (const auto &section : image.sections) {
                points.push_back(section.rva);
                points.push_back(section.rva + uint64_t{section.size} - 1);
            }

            for (const auto &entry : image.rows) {
                points.push_back(entry.rva);
                points.push_back(entry.rva + entry.size - 1);
                points.push_back(entry.rva + entry.size);
            }

            if (chance(25)) {
                return below(image.size);
            }

            const auto point = points[below(points.size())];
            const int64_t jitter = static_cast<int64_t>(below(9)) - 4;
            const auto shifted = static_cast<int64_t>(point) + (chance(50) ? jitter : 0);
            return static_cast<uint64_t>(
                std::clamp<int64_t>(shifted, 0, static_cast<int64_t>(image.size) - 1));
        }

        // An address with at least room bytes before the end of its image or heap block,
        // often inside a heap block or a row, whose bytes are lent.
        TraceAddress Generator::address(const Trace &trace, uint64_t room) {
            // A reservation's bytes are reserved without access, so every access there faults.
            if (!reservations.empty() && chance(10)) {
                const auto &[name, size] = reservations[below(reservations.size())];

                if (size >= room) {
                    return {name, static_cast<int64_t>(below(size - room + 1))};
                }
            }

            if (!blocks.empty() && chance(25)) {
                const auto &[name, size] = blocks[below(blocks.size())];

                if (size >= room) {
                    return {name, static_cast<int64_t>(below(size - room + 1))};
                }
            }

            const auto &rows = trace.image.rows;

            if (!rows.empty() && chance(40)) {
                const auto &lent = rows[below(rows.size())];

                if (lent.size >= room && lent.rva + lent.size <= trace.image.size) {
                    return {"image", static_cast<int64_t>(lent.rva + below(lent.size - room + 1))};
                }
            }

            const auto offset = std::min(imageOffset(trace), trace.image.size - room);
            return {"image", static_cast<int64_t>(offset)};
        }

        // A bounded reservation, mostly at a chosen base, or a release of one.
        TraceOp Generator::reservationOp(const Trace &trace) {
            TraceOp next;

            if (!reservations.empty() && chance(35)) {
                const auto index = below(reservations.size());
                next.operation = TraceOperation::Release;
                // An interior address or the image base names no reservation.
                next.address =
                    chance(85)
                        ? TraceAddress{reservations[index].first, 0}
                        : (chance(50) ? TraceAddress{reservations[index].first, INT64_C(0x10000)}
                                      : TraceAddress{"image", 0});

                // A later release of the same reservation is invalid.
                if (chance(80)) {
                    reservations.erase(reservations.begin() + static_cast<std::ptrdiff_t>(index));
                }

                return next;
            }

            next.operation = TraceOperation::Reserve;
            next.name = "v" + std::to_string(names++);
            next.size = (1 + (chance(80) ? below(16) : below(64))) * modelPage;

            // Rarely a size that is not whole pages, which validation refuses.
            if (chance(3)) {
                next.size = chance(50) ? 0 : next.size - 1;
            }

            if (chance(30)) {
                // Explicit bases: the image's own range, the lowest user granule, a high
                // granule, an unaligned address and the last granules of the envelope.
                const TraceAddress bases[]{
                    {"image", 0},
                    {"image", static_cast<int64_t>((trace.image.size + 0xffff) & ~0xffffULL)},
                    {"", INT64_C(0x10000)},
                    {"", INT64_C(0x7ff000000000)},
                    {"", INT64_C(0x20001000)},
                    {"", INT64_C(0x7ffffffe0000)},
                    {"", INT64_C(0x7fffffff0000)}};
                next.placed = true;
                next.address = bases[below(std::size(bases))];
            }

            reservations.emplace_back(next.name, std::max<uint64_t>(next.size, 1));
            return next;
        }

        TraceOp Generator::op(const Trace &trace) {
            TraceOp next;

            if (chance(8)) {
                return reservationOp(trace);
            }

            const auto roll = below(100);

            if (roll < 25) {
                const auto size = chance(85) ? 1 + below(16) : 1 + below(modelPage + 256);
                next.operation = TraceOperation::Write;
                next.bytes.resize(std::min(size, trace.image.size));

                for (auto &byte : next.bytes) {
                    byte = static_cast<uint8_t>(below(256));
                }

                next.address = address(trace, next.bytes.size());
            } else if (roll < 35) {
                next.operation = TraceOperation::Read;
                next.size = 1 + below(32);
                next.address = address(trace, next.size);
            } else if (roll < 50) {
                next.operation = TraceOperation::Query;
                next.size = chance(10) ? below(48) : 48 + below(3 * modelPage);
                next.output = address(trace, 48);

                if (next.output.symbol == "image" && chance(80)) {
                    next.output.offset &= ~int64_t{7};
                }

                // Often a whole heap block, which is lent, writable and 16-byte aligned.
                if (!blocks.empty() && chance(40)) {
                    const auto &[name, size] = blocks[below(blocks.size())];
                    next.output = {name, 0};
                    next.size = 48 + below(std::max<uint64_t>(size, 48) - 47);
                }

                next.address =
                    chance(5) ? TraceAddress{"", INT64_C(0x7fffffff0000)} : address(trace, 1);
            } else if (roll < 65) {
                constexpr uint32_t protections[]{2, 4, 4, 2, 0x10, 0};
                next.operation = TraceOperation::Protect;
                next.value = protections[below(std::size(protections))];
                next.size = below(2 * modelPage + 1);
                next.address = address(trace, 1);
                const auto &sections = trace.image.sections;

                // Often one page of a section, which a full row may make eligible.
                if (!sections.empty() && chance(50)) {
                    const auto &section = sections[below(sections.size())];
                    const auto pages = (uint64_t{section.size} + modelPageMask) / modelPage;
                    next.address = {"image",
                                    static_cast<int64_t>(section.rva + below(pages) * modelPage)};
                    next.size = 1 + below(modelPage);
                }

                next.output = !blocks.empty() && chance(50)
                                  ? TraceAddress{blocks[below(blocks.size())].first, 0}
                                  : address(trace, 4);
            } else if (roll < 73) {
                next.operation = TraceOperation::Resolve;
                next.size = uint64_t{1} << below(4);
                next.value = chance(50) ? r : FORGE_RT_WRITE;
                next.address = address(trace, next.size);
            } else if (roll < 81) {
                next.operation = TraceOperation::Malloc;
                next.name = "h" + std::to_string(names++);
                next.size = chance(80) ? 1 + below(256) : modelPage;
                blocks.emplace_back(next.name, std::max<uint64_t>(next.size, 1));
            } else if (roll < 86) {
                next.operation = TraceOperation::Free;

                if (blocks.empty() || chance(10)) {
                    next.address = {"", 0};
                } else {
                    const auto index = below(blocks.size());
                    // An interior pointer names no block, so the free is invalid.
                    next.address = {blocks[index].first, chance(10) ? 8 : 0};

                    // A later free of the same block is a double free, and its bytes are gone.
                    if (chance(80)) {
                        blocks.erase(blocks.begin() + static_cast<std::ptrdiff_t>(index));
                    }
                }
            } else if (roll < 95) {
                // Most injections target allocations; some target the host mapping of a
                // reservation, which only a reserve reaches.
                next.operation = chance(80) ? TraceOperation::Inject : TraceOperation::InjectNative;
                next.number = next.operation == TraceOperation::Inject ? 1 + below(6) : 1;
            } else if (roll < 99) {
                next.operation = TraceOperation::Limit;
                next.relative = chance(70);
                next.number = next.relative ? below(2 * modelPage) : UINT64_MAX;
            } else {
                next.operation = TraceOperation::Identities;
                next.number = below(3);
            }

            return next;
        }

        Trace Generator::generate() {
            Trace trace;
            char name[48];
            std::snprintf(name, sizeof(name), "property-%016" PRIx64, seed);
            trace.name = name;
            image(trace);
            const auto count = 20 + below(30);

            for (uint64_t i = 0; i < count; ++i) {
                trace.ops.push_back(op(trace));
            }

            // An injection applies to the next operation, so none ends the sequence.
            if (trace.ops.back().operation == TraceOperation::Inject ||
                trace.ops.back().operation == TraceOperation::InjectNative) {
                trace.ops.pop_back();
            }

            return trace;
        }

        bool failsAt(const Trace &trace, uint64_t base) {
            const auto result = replay(trace, base);
            return !result.passed && !result.invalid;
        }

        // Delta debugging over operations, then over rows, then halving sizes.
        Trace shrink(Trace trace, uint64_t base) {
            for (size_t chunk = std::max<size_t>(trace.ops.size() / 2, 1); chunk >= 1;) {
                bool removed = false;

                for (size_t start = 0; start < trace.ops.size();) {
                    auto candidate = trace;
                    const auto end = std::min(start + chunk, candidate.ops.size());
                    candidate.ops.erase(candidate.ops.begin() + static_cast<std::ptrdiff_t>(start),
                                        candidate.ops.begin() + static_cast<std::ptrdiff_t>(end));

                    if (failsAt(candidate, base)) {
                        trace = std::move(candidate);
                        removed = true;
                    } else {
                        start += chunk;
                    }
                }

                if (!removed) {
                    if (chunk == 1) {
                        break;
                    }

                    chunk /= 2;
                }
            }

            for (size_t row = trace.image.rows.size(); row-- > 0;) {
                auto candidate = trace;
                candidate.image.rows.erase(candidate.image.rows.begin() +
                                           static_cast<std::ptrdiff_t>(row));

                if (failsAt(candidate, base)) {
                    trace = std::move(candidate);
                }
            }

            for (auto &op : trace.ops) {
                for (;;) {
                    auto candidate = trace;
                    auto &smaller = candidate.ops[static_cast<size_t>(&op - trace.ops.data())];

                    if (smaller.bytes.size() > 1) {
                        smaller.bytes.resize(smaller.bytes.size() / 2);
                    } else if (smaller.operation == TraceOperation::Reserve) {
                        // Whole pages, so that the smaller reservation stays valid.
                        if (smaller.size <= modelPage || (smaller.size & modelPageMask) != 0) {
                            break;
                        }

                        smaller.size = std::max(modelPage, (smaller.size / 2) & ~modelPageMask);
                    } else if (smaller.operation != TraceOperation::Malloc &&
                               smaller.operation != TraceOperation::Resolve && smaller.size > 1) {
                        smaller.size /= 2;
                    } else {
                        break;
                    }

                    if (!failsAt(candidate, base)) {
                        break;
                    }

                    trace = std::move(candidate);
                }
            }

            return trace;
        }

        std::vector<uint64_t> propertySeeds() {
            if (const char *chosen = std::getenv("FORGE_MEMORY_PROPERTY_SEED")) {
                return {std::strtoull(chosen, nullptr, 0)};
            }

            // The recorded seed list. Changing it changes the qualified sequences.
            constexpr uint64_t seedCount = 96;
            std::vector<uint64_t> seeds;
            seeds.reserve(seedCount);

            for (uint64_t i = 0; i < seedCount; ++i) {
                seeds.push_back(0x4d454d32a4000000ULL + i);
            }

            return seeds;
        }

        // A counted sweep of one operation: every allocation it makes, or every host mapping it
        // acquires, in turn, in a fresh occurrence, then the retry. Returns an empty string when
        // the sweep qualifies.
        struct Sweep {
            std::string failure;
            uint64_t points = 0;
            std::vector<uint64_t> native;
            TraceOutcome reference; // The outcome of the uninjected run.
        };

        Sweep sweep(const Trace &trace, size_t index, bool infallible, bool hostMappings = false) {
            Sweep outcome;
            const auto base = replayBases(trace)[1];
            // A discarded first run initializes function-local statics, which allocate once.
            replay(trace, base);
            const auto reference = replay(trace, base, {index, {}});

            if (!reference.passed) {
                outcome.failure = "reference: " + reference.failure;
                return outcome;
            }

            const auto &target = reference.ops[index];
            outcome.points = hostMappings ? target.nativeAttempts : target.attempts;
            outcome.native = target.native;
            outcome.reference = target.outcome;

            if (infallible != (outcome.points == 0)) {
                outcome.failure = infallible ? "an infallible operation allocated"
                                             : "the sweep found nothing to inject";
                return outcome;
            }

            if (infallible && target.nativeAttempts != 0) {
                outcome.failure = "an infallible operation acquired a host mapping";
                return outcome;
            }

            for (uint64_t ordinal = 1; ordinal <= outcome.points + 1; ++ordinal) {
                // Inject, then retry the same operation in the same occurrence. The ordinal
                // after the last allocation is never reached, and the operation succeeds.
                const bool reached = ordinal <= outcome.points;
                auto injected = trace;
                auto expected = trace.ops[index];
                expected.expected = target.outcome;

                if (reached) {
                    injected.ops.insert(
                        injected.ops.begin() + static_cast<std::ptrdiff_t>(index) + 1, expected);
                } else {
                    injected.ops[index] = expected;
                }

                TraceOp inject;
                inject.operation =
                    hostMappings ? TraceOperation::InjectNative : TraceOperation::Inject;
                inject.number = ordinal;
                injected.ops.insert(injected.ops.begin() + static_cast<std::ptrdiff_t>(index),
                                    inject);
                const auto attempt = replay(injected, base, {index + 1, target.native});
                const auto &failed =
                    attempt.ops.size() > index + 1 ? attempt.ops[index + 1] : ReplayedOp{};

                if (!attempt.passed) {
                    outcome.failure = "ordinal " + std::to_string(ordinal) + ": " + attempt.failure;
                    return outcome;
                }

                if (failed.consumed != reached) {
                    outcome.failure = "ordinal " + std::to_string(ordinal) +
                                      (reached ? " was not reached" : " was reached");
                    return outcome;
                }

                // Native acquisitions made before a failure are released when it returns.
                for (const auto native : target.native) {
                    if (reached && native < ordinal && native <= failed.records.size() &&
                        !failed.records[native - 1].released) {
                        outcome.failure = "ordinal " + std::to_string(ordinal) +
                                          " left native acquisition " + std::to_string(native);
                        return outcome;
                    }
                }
            }

            return outcome;
        }

        Trace sweepFixture(const char *text) {
            std::string error;
            auto parsed = parseTrace(text, error);

            if (!parsed) {
                abortWith("sweep fixture: " + error);
            }

            return *parsed;
        }

        // One image for every modeled transaction: a written page, a pristine output page, a
        // page half lent by its row, a committed page without a row and a read-only page.
        constexpr const char *sweepImage = R"(forge-memory-trace 1
name sweep
image 7 0x7000 headers 0x400
section 0x1000 0x5000 rw
section 0x6000 0x1000 r
template 0x6000 writable fill 0xa5
row 0x1000 0x2000 0 0 rw
row 0x3800 0x800 0 0x2800 rw
row 0x5000 0x1000 0 0x4000 rw
row 0x6000 0x1000 0 0x5000 r
)";

        // Fifteen eligible pages, so alternate protections keep adding page-state runs.
        constexpr const char *growthImage = R"(forge-memory-trace 1
name sweep-growth
image 6 0x10000
section 0x1000 0xf000 rw
template 0xf000 writable
row 0x1000 0xf000 0 0 rw
)";
    } // namespace

    unsigned replayFile(const std::string &file) {
        std::string error;
        const auto trace = parseTrace(readFile(file), error);

        if (!trace) {
            abortWith(file + ": " + error);
        }

        unsigned replays = 0;

        for (const auto base : replayBases(*trace)) {
            const auto result = replay(*trace, base);

            if (!result.passed) {
                abortWith(file + ": " + result.failure);
            }

            ++replays;
        }

        return replays;
    }

    unsigned replayCorpus(const std::string &directory) {
        std::vector<std::filesystem::path> files;

        for (const auto *folder : {"", "regressions"}) {
            const auto path = std::filesystem::path(directory) / folder;

            if (!std::filesystem::is_directory(path)) {
                continue;
            }

            for (const auto &entry : std::filesystem::directory_iterator(path)) {
                if (entry.path().extension() == ".trace") {
                    files.push_back(entry.path());
                }
            }
        }

        std::ranges::sort(files);
        REQUIRE(!files.empty());
        unsigned replays = 0;

        for (const auto &file : files) {
            replays += replayFile(file.string());
        }

        std::printf("memory traces: %zu files, %u replays\n", files.size(), replays);
        return replays;
    }

    unsigned runProperties() {
        unsigned sequences = 0;
        // Outcomes reached, by operation, so a generator change that stops exercising a
        // result class is visible in the log.
        std::map<std::string, unsigned> reached;
        unsigned injections = 0;
        constexpr const char *operations[]{
            "write",  "read",         "resolve", "protect", "query",      "malloc",
            "free",   "reserve",      "release", "limit",   "identities", "backing-identities",
            "inject", "inject-native"};

        const bool chosen = std::getenv("FORGE_MEMORY_PROPERTY_SEED") != nullptr;

        for (const auto seed : propertySeeds()) {
            const auto trace = Generator(seed).generate();

            // A chosen seed prints its sequence, so it can be kept as a trace file.
            if (chosen) {
                std::printf("%s", formatTrace(trace).c_str());
            }

            for (const auto base : replayBases(trace)) {
                const auto result = replay(trace, base);
                ++sequences;

                if (result.passed) {
                    for (size_t i = 0; i < trace.ops.size(); ++i) {
                        const auto operation = trace.ops[i].operation;
                        auto outcome = result.ops[i].outcome;
                        injections += result.ops[i].consumed ? 1 : 0;

                        if (operation >= TraceOperation::Limit) {
                            continue;
                        }

                        // Classes, not values: drop addresses, old protections and sizes.
                        outcome.address = {};

                        if (outcome.kind != TraceOutcome::Kind::Fault &&
                            outcome.kind != TraceOutcome::Kind::Failed) {
                            outcome.number = 0;
                        }

                        auto text = describeOutcome(outcome);

                        if (outcome.kind == TraceOutcome::Kind::Fault) {
                            // Keep the reason and the access, not the address.
                            text = "fault " + text.substr(text.find(' ', 6) + 1);
                        } else if (outcome.kind == TraceOutcome::Kind::Changed) {
                            text = "changed";
                        }

                        ++reached[std::string(operations[static_cast<size_t>(operation)]) + " -> " +
                                  text];
                    }

                    continue;
                }

                if (result.invalid) {
                    abortWith("generated an invalid trace: " + result.failure);
                }

                const auto minimized = shrink(trace, base);
                const auto text = formatTrace(minimized);
                std::fprintf(stderr,
                             "property seed 0x%016" PRIx64 " failed at base 0x%" PRIx64
                             ": %s\nminimized trace:\n%s",
                             seed, base, result.failure.c_str(), text.c_str());

                if (const char *output = std::getenv("FORGE_MEMORY_TRACE_OUTPUT")) {
                    std::ofstream(output) << text;
                }

                std::abort();
            }
        }

        std::printf("memory properties: %zu seeds, %u sequences\n", propertySeeds().size(),
                    sequences);
        std::printf("  injected failures reached: %u\n", injections);

        for (const auto &[text, count] : reached) {
            std::printf("  %s: %u\n", text.c_str(), count);
        }

        return sequences;
    }

    void sweepModeledTransactions() {
        using Kind = TraceOutcome::Kind;

        struct Transaction {
            const char *name;
            const char *ops;
            bool infallible;
            // The successful outcome the uninjected reference must reach, so a reference that
            // failed cannot qualify retries that fail the same way.
            Kind reference;
            // Sweep the first operation that allocates, rather than the last operation. Record
            // capacity grows geometrically, so only some insertions acquire storage.
            bool firstAllocating = false;
            const char *image = sweepImage;
            // Also sweep every host mapping acquisition, which must reach at least one.
            bool hostMappings = false;
        };

        const Transaction transactions[]{
            {"checked write", "write image+0x1ffe 0102030405\n", false, Kind::Ok},
            {"scalar write resolution", "resolve image+0x2000 8 w\n", false, Kind::Pointer},
            {"VirtualProtect, pristine output", "protect image+0x1000 0x1000 2 image+0x2008\n",
             false, Kind::Changed},
            {"VirtualProtect, run growth",
             "protect image+0x2000 0x1000 2 h0\nprotect image+0x4000 0x1000 2 h0\n"
             "protect image+0x6000 0x1000 2 h0\nprotect image+0x8000 0x1000 2 h0\n"
             "protect image+0xa000 0x1000 2 h0\nprotect image+0xc000 0x1000 2 h0\n"
             "protect image+0xe000 0x1000 2 h0\n",
             false, Kind::Changed, true, growthImage},
            {"VirtualQuery, mixed omitted probe", "query image+0x3000 image+0x3fd0 0x49\n", false,
             Kind::Described},
            {"heap allocation", "malloc h1 24\n", false, Kind::Ok},
            {"heap free", "free h0\n", true, Kind::Ok},
            {"sparse reservation", "reserve v0 0x5000\n", false, Kind::Ok, false, sweepImage, true},
            {"placed sparse reservation", "reserve v0 0x3000 at 0x7ff000000000\n", false, Kind::Ok,
             false, sweepImage, true},
            {"reservation release", "reserve v0 0x5000\nrelease v0\n", true, Kind::Ok},
            {"checked read", "read image+0x1000 8\n", true, Kind::Ok},
        };

        for (const auto &transaction : transactions) {
            auto text = std::string(transaction.image) + "malloc h0 16\n" + transaction.ops;
            auto trace = sweepFixture(text.c_str());
            auto index = trace.ops.size() - 1;

            if (transaction.firstAllocating) {
                const auto warm = replay(trace, replayBases(trace)[1]);
                index = 1;

                while (index < warm.ops.size() && warm.ops[index].attempts == 0) {
                    ++index;
                }

                if (index == warm.ops.size()) {
                    abortWith(std::string("sweep ") + transaction.name + ": nothing allocates");
                }

                trace.ops.resize(index + 1);
            }

            const auto result = sweep(trace, index, transaction.infallible);

            if (!result.failure.empty()) {
                abortWith(std::string("sweep ") + transaction.name + ": " + result.failure);
            }

            if (result.reference.kind != transaction.reference) {
                abortWith(std::string("sweep ") + transaction.name + ": the reference reached " +
                          describeOutcome(result.reference));
            }

            std::printf("sweep %s (op %zu): %" PRIu64 " allocation points, native at",
                        transaction.name, index, result.points);

            for (const auto native : result.native) {
                std::printf(" %" PRIu64, native);
            }

            std::printf("%s\n", result.native.empty() ? " none" : "");

            if (!transaction.hostMappings) {
                continue;
            }

            const auto mapped = sweep(trace, index, false, true);

            if (!mapped.failure.empty()) {
                abortWith(std::string("sweep ") + transaction.name +
                          ", host mappings: " + mapped.failure);
            }

            std::printf("sweep %s (op %zu): %" PRIu64 " host mapping points\n", transaction.name,
                        index, mapped.points);
        }

        // A sweep of an operation that allocates nothing, declared fallible, must fail.
        const auto empty =
            sweepFixture((std::string(sweepImage) + "read image+0x1000 8\n").c_str());
        REQUIRE(sweep(empty, 0, false).failure == "the sweep found nothing to inject");
        REQUIRE(sweep(empty, 0, false, true).failure == "the sweep found nothing to inject");
    }
} // namespace forge::test
