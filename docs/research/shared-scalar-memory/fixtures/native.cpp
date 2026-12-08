#include "helpers.h"

#include <algorithm>
#include <array>
#include <atomic>
#include <barrier>
#include <charconv>
#include <chrono>
#include <cstdint>
#include <exception>
#include <iostream>
#include <latch>
#include <map>
#include <stdexcept>
#include <string>
#include <string_view>
#include <thread>

namespace {
    using shared_scalar::Access;
    using shared_scalar::Operations;
    using shared_scalar::Order;
    using shared_scalar::Path;

    constexpr std::array orders{Order::Relaxed, Order::AcquireRelease, Order::Sequential};
    constexpr std::array paths{Path::Checked, Path::Optimized};
    constexpr std::uint64_t patternA = 0xaaaaaaaaaaaaaaaaULL;
    constexpr std::uint64_t patternB = 0x5555555555555555ULL;
    constexpr unsigned pollBudget = 1000000000;

    template <typename T> struct Cell {
        alignas(sizeof(T)) T value = 0;

        Access access() { return {&value, &value, sizeof(T), sizeof(T) * 8, true, true}; }
    };

    // Each worker owns its own PathAccess, including failure bookkeeping. Only the scalar
    // object is shared. The immutable access description borrows that object's owner.
    struct PathAccess {
        Access access;
        Path path;
        Order order;
        Operations operations;
        bool failed = false;

        PathAccess(Access access, Path path, Order order)
            : access(access), path(path), order(order),
              operations(shared_scalar::optimizedOperations(access.width, order)) {}

        std::uint64_t load() {
            if (path == Path::Optimized) {
                return operations.load(access.address);
            }

            std::uint64_t result = 0;

            if (!shared_scalar::checkedLoad(access, order, result)) {
                failed = true;
            }

            return result;
        }

        void store(std::uint64_t value) {
            if (path == Path::Optimized) {
                operations.store(access.address, value);
                return;
            }

            if (!shared_scalar::checkedStore(access, order, value)) {
                failed = true;
            }
        }
    };

    struct Result {
        const char *name;
        unsigned width;
        Order order;
        Path writer;
        Path reader;
        std::uint64_t iterations;
        std::uint64_t observations = 0;
        std::uint64_t forbidden = 0;
        std::map<std::string, std::uint64_t> outcomes{};

        bool emit(bool accessFailed = false) {
            if (accessFailed) {
                forbidden = std::max<std::uint64_t>(1, forbidden);
            }

            const auto timeout = outcomes.find("timeout");
            const bool complete = timeout == outcomes.end() || timeout->second == 0;
            const bool passed = forbidden == 0 && observations == iterations && complete;
            std::cout << "{\"case\":\"" << name << "\",\"width\":" << width << ",\"mode\":\""
                      << shared_scalar::orderName(order) << "\",\"writer\":\""
                      << shared_scalar::pathName(writer) << "\",\"reader\":\""
                      << shared_scalar::pathName(reader) << "\",\"iterations\":" << iterations
                      << ",\"observations\":" << observations << ",\"forbidden\":" << forbidden
                      << ",\"outcomes\":{";
            bool first = true;

            for (const auto &[name, count] : outcomes) {
                if (!first) {
                    std::cout << ',';
                }

                first = false;
                std::cout << '"' << name << "\":" << count;
            }

            std::cout << "},\"status\":\"" << (passed ? "passed" : "failed") << "\"}\n";
            return passed;
        }
    };

    // A fixture worker set owns its threads. Barriers and borrowed cells are declared before
    // this guard and remain alive until every join completes, including failed construction.
    struct Workers {
        std::thread first;
        std::thread second;

        ~Workers() {
            if (first.joinable()) {
                first.join();
            }

            if (second.joinable()) {
                second.join();
            }
        }
    };

    // Gate publication prevents a partially constructed worker set from entering a barrier.
    // If second-thread creation fails, the first returns and is joined before owners unwind.
    template <typename First, typename Second, typename Coordinator>
    void runWorkers(First firstTask, Second secondTask, Coordinator coordinate) {
        std::latch ready{1};
        std::atomic<bool> cancelled{false};
        auto firstBody = [&] {
            ready.wait();

            if (!cancelled.load(std::memory_order_relaxed)) {
                firstTask();
            }
        };
        auto secondBody = [&] {
            ready.wait();

            if (!cancelled.load(std::memory_order_relaxed)) {
                secondTask();
            }
        };
        Workers workers;
        workers.first = std::thread(firstBody);

        try {
            workers.second = std::thread(secondBody);
        } catch (...) {
            cancelled.store(true, std::memory_order_relaxed);
            ready.count_down();
            throw;
        }

        ready.count_down();
        coordinate();
    }

    template <typename T>
    bool sequential(Order order, Path writePath, Path readPath, std::uint64_t iterations) {
        Cell<T> cell;
        PathAccess writer(cell.access(), writePath, order);
        PathAccess reader(cell.access(), readPath, order);
        Result result{"sequential", sizeof(T) * 8, order, writePath, readPath, iterations};
        result.outcomes = {{"okay", 0}, {"mismatch", 0}};

        for (std::uint64_t trial = 0; trial < iterations; ++trial) {
            writer.store(patternA);
            const auto first = reader.load();
            writer.store(patternB);
            const auto second = reader.load();
            const bool okay = first == static_cast<T>(patternA) &&
                              second == static_cast<T>(patternB) &&
                              writer.access.address == reader.access.address;
            ++result.outcomes[okay ? "okay" : "mismatch"];
            result.forbidden += !okay;
            ++result.observations;
        }

        return result.emit(writer.failed || reader.failed);
    }

    template <typename T>
    bool atomicity(Order order, Path writePath, Path readPath, std::uint64_t iterations) {
        Cell<T> cell;
        cell.value = static_cast<T>(patternA);
        PathAccess writer(cell.access(), writePath, order);
        PathAccess reader(cell.access(), readPath, order);
        Result result{"atomicity", sizeof(T) * 8, order, writePath, readPath, iterations};
        std::array<std::uint64_t, 3> counts{};
        std::barrier start{2};
        auto write = [&] {
            start.arrive_and_wait();

            for (std::uint64_t trial = 0; trial < iterations; ++trial) {
                writer.store(patternB);
                writer.store(patternA);
            }
        };
        auto read = [&] {
            start.arrive_and_wait();

            for (std::uint64_t trial = 0; trial < iterations; ++trial) {
                const auto value = reader.load();

                if (value == static_cast<T>(patternA)) {
                    ++counts[0];
                } else if (value == static_cast<T>(patternB)) {
                    ++counts[1];
                } else {
                    ++counts[2];
                    ++result.forbidden;
                }

                ++result.observations;
            }
        };
        runWorkers(write, read, [] {});
        result.outcomes = {{"a", counts[0]}, {"b", counts[1]}, {"invalid", counts[2]}};
        return result.emit(writer.failed || reader.failed);
    }

    bool poll(PathAccess &flag) {
        // A fixed small iteration budget measured CPU speed rather than scheduler opportunity.
        // The elapsed-time budget and outer process timeout bound failure without claiming
        // fairness. A timeout is incomplete observation, not a forbidden memory-model value.
        const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(2);

        for (unsigned attempt = 0; attempt < pollBudget; ++attempt) {
            if (flag.load() == 1) {
                return true;
            }

            if (attempt % 64 == 63) {
                std::this_thread::yield();

                if (std::chrono::steady_clock::now() >= deadline) {
                    return false;
                }
            }
        }

        return false;
    }

    template <typename T>
    bool publication(Order order, Path writePath, Path readPath, std::uint64_t iterations,
                     bool withPayload) {
        Cell<T> flag;
        std::array<T, 2> payload{};
        PathAccess writer(flag.access(), writePath, order);
        PathAccess reader(flag.access(), readPath, order);
        Result result{withPayload ? "publication" : "polling",
                      sizeof(T) * 8,
                      order,
                      writePath,
                      readPath,
                      iterations};
        std::array<std::uint64_t, 3> counts{};
        std::barrier phase{3};
        auto write = [&] {
            for (std::uint64_t trial = 0; trial < iterations; ++trial) {
                phase.arrive_and_wait();

                if (withPayload) {
                    payload = {static_cast<T>(patternA), static_cast<T>(patternB)};
                }

                writer.store(1);
                phase.arrive_and_wait();
            }
        };
        auto read = [&] {
            for (std::uint64_t trial = 0; trial < iterations; ++trial) {
                phase.arrive_and_wait();
                const bool observed = poll(reader);

                if (!observed) {
                    ++counts[2];
                } else if (!withPayload || (payload[0] == static_cast<T>(patternA) &&
                                            payload[1] == static_cast<T>(patternB))) {
                    ++counts[0];
                } else {
                    ++counts[1];
                    ++result.forbidden;
                }

                ++result.observations;
                phase.arrive_and_wait();
            }
        };
        auto coordinate = [&] {
            for (std::uint64_t trial = 0; trial < iterations; ++trial) {
                // The phase barrier establishes exclusive reset before either worker proceeds.
                // No non-atomic payload read occurs unless the release/acquire flag published it.
                flag.value = 0;
                payload = {};
                phase.arrive_and_wait();
                phase.arrive_and_wait();
            }
        };
        runWorkers(write, read, coordinate);
        result.outcomes = withPayload ? std::map<std::string, std::uint64_t>{{"okay", counts[0]},
                                                                             {"stale", counts[1]},
                                                                             {"timeout", counts[2]}}
                                      : std::map<std::string, std::uint64_t>{
                                            {"observed", counts[0]}, {"timeout", counts[2]}};
        return result.emit(writer.failed || reader.failed);
    }

    enum class Litmus : std::uint8_t { MessagePassing, StoreBuffering, LoadBuffering };

    const char *litmusName(Litmus kind) {
        switch (kind) {
        case Litmus::MessagePassing:
            return "mp";
        case Litmus::StoreBuffering:
            return "sb";
        case Litmus::LoadBuffering:
            return "lb";
        }

        throw std::invalid_argument("unknown litmus");
    }

    bool forbiddenOutcome(Litmus kind, Order order, std::uint64_t first, std::uint64_t second) {
        if (first > 1 || second > 1) {
            return true;
        }

        if (kind == Litmus::MessagePassing) {
            return order != Order::Relaxed && first == 1 && second == 0;
        }

        if (kind == Litmus::StoreBuffering) {
            return order == Order::Sequential && first == 0 && second == 0;
        }

        return order != Order::Relaxed && first == 1 && second == 1;
    }

    void firstLitmus(Litmus kind, PathAccess &x, PathAccess &y, std::uint64_t &result) {
        switch (kind) {
        case Litmus::MessagePassing:
            x.store(1);
            y.store(1);
            return;
        case Litmus::StoreBuffering:
            x.store(1);
            result = y.load();
            return;
        case Litmus::LoadBuffering:
            result = y.load();
            x.store(1);
            return;
        }
    }

    void secondLitmus(Litmus kind, PathAccess &x, PathAccess &y, std::uint64_t &first,
                      std::uint64_t &second) {
        switch (kind) {
        case Litmus::MessagePassing:
            first = y.load();
            second = x.load();
            return;
        case Litmus::StoreBuffering:
            y.store(1);
            second = x.load();
            return;
        case Litmus::LoadBuffering:
            second = x.load();
            y.store(1);
            return;
        }
    }

    bool litmus(Litmus kind, Order order, Path firstPath, Path secondPath,
                std::uint64_t iterations) {
        Cell<std::uint64_t> x;
        Cell<std::uint64_t> y;
        PathAccess firstX(x.access(), firstPath, order);
        PathAccess firstY(y.access(), firstPath, order);
        PathAccess secondX(x.access(), secondPath, order);
        PathAccess secondY(y.access(), secondPath, order);
        Result result{litmusName(kind), 64, order, firstPath, secondPath, iterations};
        std::array<std::uint64_t, 5> counts{};
        std::uint64_t firstRead = 0;
        std::uint64_t secondRead = 0;
        std::barrier phase{3};
        auto first = [&] {
            for (std::uint64_t trial = 0; trial < iterations; ++trial) {
                phase.arrive_and_wait();
                firstLitmus(kind, firstX, firstY, firstRead);
                phase.arrive_and_wait();
            }
        };
        auto second = [&] {
            for (std::uint64_t trial = 0; trial < iterations; ++trial) {
                phase.arrive_and_wait();
                secondLitmus(kind, secondX, secondY, firstRead, secondRead);
                phase.arrive_and_wait();
            }
        };
        auto coordinate = [&] {
            for (std::uint64_t trial = 0; trial < iterations; ++trial) {
                x.value = 0;
                y.value = 0;
                firstRead = 0;
                secondRead = 0;
                phase.arrive_and_wait();
                phase.arrive_and_wait();

                if (firstRead > 1 || secondRead > 1) {
                    ++counts[4];
                } else {
                    ++counts[firstRead * 2 + secondRead];
                }

                result.forbidden += forbiddenOutcome(kind, order, firstRead, secondRead);
                ++result.observations;
            }
        };
        runWorkers(first, second, coordinate);
        result.outcomes = {{"00", counts[0]},
                           {"01", counts[1]},
                           {"10", counts[2]},
                           {"11", counts[3]},
                           {"invalid", counts[4]}};
        return result.emit(firstX.failed || firstY.failed || secondX.failed || secondY.failed);
    }

    template <typename T> bool authority() {
        Cell<T> cell;
        cell.value = static_cast<T>(patternA);
        Result result{"authority",   sizeof(T) * 8, Order::Sequential,
                      Path::Checked, Path::Checked, 6};
        result.outcomes = {{"rejected", 0}, {"accepted", 0}};
        auto deniedRead = cell.access();
        deniedRead.readable = false;
        auto deniedWrite = cell.access();
        deniedWrite.writable = false;
        auto shortRange = cell.access();
        shortRange.extent = 0;
        auto wrongIdentity = cell.access();
        wrongIdentity.identity = nullptr;
        std::uint64_t value = patternB;
        const std::array rejected{
            !shared_scalar::checkedLoad(deniedRead, Order::Sequential, value) && value == patternB,
            !shared_scalar::checkedStore(deniedWrite, Order::Sequential, patternB),
            !shared_scalar::checkedStore(shortRange, Order::Sequential, patternB),
            !shared_scalar::checkedStore(wrongIdentity, Order::Sequential, patternB),
            !shared_scalar::checkedLoad(cell.access(), Order::Unsupported, value) &&
                value == patternB,
            !shared_scalar::checkedStore(cell.access(), Order::Unsupported, patternB)};

        for (bool denied : rejected) {
            const bool okay = denied && cell.value == static_cast<T>(patternA);
            ++result.outcomes[okay ? "rejected" : "accepted"];
            result.forbidden += !okay;
            ++result.observations;
        }

        return result.emit();
    }

    template <typename T> bool scalarCases(std::uint64_t iterations) {
        bool passed = authority<T>();

        for (const auto order : orders) {
            for (const auto writer : paths) {
                for (const auto reader : paths) {
                    passed = sequential<T>(order, writer, reader, iterations) && passed;
                    passed = atomicity<T>(order, writer, reader, iterations) && passed;

                    if (order != Order::Relaxed) {
                        passed = publication<T>(order, writer, reader, iterations, true) && passed;
                        passed = publication<T>(order, writer, reader, iterations, false) && passed;
                    }
                }
            }
        }

        return passed;
    }

    std::uint64_t parseIterations(int count, char **arguments) {
        if (count == 1) {
            return 2000;
        }

        if (count != 3 || std::string_view(arguments[1]) != "--iterations") {
            throw std::invalid_argument("usage: shared-scalar-native [--iterations 1..100000]");
        }

        const std::string_view text(arguments[2]);
        std::uint64_t value = 0;
        const auto parsed = std::from_chars(text.data(), text.data() + text.size(), value);

        if (parsed.ec != std::errc{} || parsed.ptr != text.data() + text.size() || value == 0 ||
            value > 100000) {
            throw std::invalid_argument("iterations must be a decimal integer in 1..100000");
        }

        return value;
    }
} // namespace

int main(int count, char **arguments) {
    try {
        const auto iterations = parseIterations(count, arguments);
        bool passed = scalarCases<std::uint8_t>(iterations);
        passed = scalarCases<std::uint16_t>(iterations) && passed;
        passed = scalarCases<std::uint32_t>(iterations) && passed;
        passed = scalarCases<std::uint64_t>(iterations) && passed;

        for (const auto kind :
             {Litmus::MessagePassing, Litmus::StoreBuffering, Litmus::LoadBuffering}) {
            for (const auto order : orders) {
                for (const auto writer : paths) {
                    for (const auto reader : paths) {
                        passed = litmus(kind, order, writer, reader, iterations) && passed;
                    }
                }
            }
        }

        return passed && std::cout.good() ? 0 : 1;
    } catch (const std::exception &error) {
        std::cerr << "shared-scalar fixture: " << error.what() << '\n';
        return 2;
    }
}
