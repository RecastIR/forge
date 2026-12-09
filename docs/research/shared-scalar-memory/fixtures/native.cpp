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
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <system_error>
#include <thread>
#include <vector>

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
    constexpr std::uint64_t writerPairsPerBatch = 32;
    constexpr std::uint64_t readerLoadsPerBatch = 1024;
    constexpr std::uint64_t writerBatchesPerYield = 64;
    constexpr std::uint64_t readerLoadsPerYield = 256;
    constexpr std::uint64_t maxWriterBatches = 1000000;
    constexpr std::uint64_t maxReaderBatches = 4096;
    constexpr auto atomicityTimeBudget = std::chrono::milliseconds(2000);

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

    struct AtomicityBatch {
        std::uint64_t writerBefore = 0;
        std::uint64_t writerAfter = 0;
        std::uint64_t a = 0;
        std::uint64_t b = 0;
        std::uint64_t invalid = 0;

        // The first publication could follow stores completed before writerBefore was read.
        // A second advance witnesses a whole intervening writer burst inside this bracket.
        bool qualifies() const {
            return writerBefore > 0 && writerAfter >= writerBefore &&
                   writerAfter - writerBefore >= 2;
        }

        void emit() const {
            std::cout << "{\"writer_before\":" << writerBefore
                      << ",\"writer_after\":" << writerAfter << ",\"a\":" << a << ",\"b\":" << b
                      << ",\"invalid\":" << invalid << '}';
        }
    };

    struct AtomicityTotals {
        std::uint64_t observations = 0;
        std::uint64_t a = 0;
        std::uint64_t b = 0;
        std::uint64_t invalid = 0;
        std::uint64_t qualifiedBatches = 0;
        std::uint64_t qualifiedA = 0;
        std::uint64_t qualifiedB = 0;
        std::uint64_t qualifiedInvalid = 0;

        void add(const AtomicityBatch &batch) {
            observations += batch.a + batch.b + batch.invalid;
            a += batch.a;
            b += batch.b;
            invalid += batch.invalid;

            if (batch.qualifies()) {
                ++qualifiedBatches;
                qualifiedA += batch.a;
                qualifiedB += batch.b;
                qualifiedInvalid += batch.invalid;
            }
        }

        std::uint64_t qualifyingObservations() const {
            return qualifiedA + qualifiedB + qualifiedInvalid;
        }

        bool covered(std::uint64_t iterations) const {
            return qualifyingObservations() >= iterations && qualifiedA > 0 && qualifiedB > 0;
        }
    };

    struct AtomicityCoverage {
        bool writerEntered = false;
        bool readerEntered = false;
        bool activePhase = false;
        std::uint64_t writerBatches = 0;
        bool timedOut = false;
        bool operationBudgetExhausted = false;
        bool constructionFailed = false;
        std::vector<AtomicityBatch> batches;

        AtomicityTotals totals() const {
            AtomicityTotals result;

            for (const auto &batch : batches) {
                result.add(batch);
            }

            return result;
        }

        bool complete(std::uint64_t iterations) const {
            return writerEntered && readerEntered && activePhase && !timedOut &&
                   !operationBudgetExhausted && !constructionFailed && totals().covered(iterations);
        }

        void emit() const {
            const auto counts = totals();
            std::cout << ",\"coverage\":{\"writer_entered\":" << (writerEntered ? "true" : "false")
                      << ",\"reader_entered\":" << (readerEntered ? "true" : "false")
                      << ",\"active_phase\":" << (activePhase ? "true" : "false")
                      << ",\"writer_batches\":" << writerBatches
                      << ",\"writer_operations\":" << writerBatches * writerPairsPerBatch * 2
                      << ",\"reader_batches\":" << batches.size()
                      << ",\"reader_operations\":" << counts.observations
                      << ",\"qualified_batches\":" << counts.qualifiedBatches
                      << ",\"qualified_observations\":" << counts.qualifyingObservations()
                      << ",\"qualified_a\":" << counts.qualifiedA
                      << ",\"qualified_b\":" << counts.qualifiedB
                      << ",\"qualified_invalid\":" << counts.qualifiedInvalid
                      << ",\"timed_out\":" << (timedOut ? "true" : "false")
                      << ",\"operation_budget_exhausted\":"
                      << (operationBudgetExhausted ? "true" : "false")
                      << ",\"construction_failed\":" << (constructionFailed ? "true" : "false")
                      << ",\"batches\":[";
            bool first = true;

            for (const auto &batch : batches) {
                if (!first) {
                    std::cout << ',';
                }

                first = false;
                batch.emit();
            }

            std::cout << "]}";
        }
    };

    struct Admission {
        bool accepted;
        bool outputUnchanged;
        bool storageUnchanged;

        bool rejectedSafely() const { return !accepted && outputUnchanged && storageUnchanged; }

        void emit() const {
            std::cout << ",\"admission\":{\"accepted\":" << (accepted ? "true" : "false")
                      << ",\"output_unchanged\":" << (outputUnchanged ? "true" : "false")
                      << ",\"storage_unchanged\":" << (storageUnchanged ? "true" : "false") << '}';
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
        std::optional<AtomicityCoverage> coverage{};
        std::optional<Admission> admission{};

        bool emit(bool accessFailed = false) {
            if (accessFailed) {
                forbidden = std::max<std::uint64_t>(1, forbidden);
            }

            const auto timeout = outcomes.find("timeout");
            const bool complete = coverage
                                      ? coverage->complete(iterations)
                                      : observations == iterations &&
                                            (timeout == outcomes.end() || timeout->second == 0);
            const bool passed = forbidden == 0 && complete;
            const char *status = "incomplete";

            if (forbidden != 0) {
                status = "failed";
            } else if (complete) {
                status = "passed";
            }

            std::cout << "{\"schema\":\"forge.shared-scalar.observation.v2\",\"case\":\"" << name
                      << "\",\"width\":" << width << ",\"mode\":\""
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

            std::cout << '}';

            if (coverage) {
                coverage->emit();
            }

            if (admission) {
                admission->emit();
            }

            // A process deadline must retain each completed record, including incompleteness.
            std::cout << ",\"status\":\"" << status << "\"}" << std::endl;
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

    struct AtomicityControl {
        const std::chrono::steady_clock::time_point deadline =
            std::chrono::steady_clock::now() + atomicityTimeBudget;
        std::atomic<bool> writerEntered{false};
        std::atomic<bool> readerEntered{false};
        std::atomic<bool> stop{false};
        std::atomic<bool> timedOut{false};
        std::atomic<bool> operationBudgetExhausted{false};
        std::atomic<std::uint64_t> writerBatches{0};

        bool expired() {
            if (std::chrono::steady_clock::now() < deadline) {
                return false;
            }

            timedOut.store(true);
            stop.store(true);
            return true;
        }

        void exhaustOperations() {
            operationBudgetExhausted.store(true);
            stop.store(true);
        }
    };

    void atomicityWriter(PathAccess &writer, AtomicityControl &control) {
        control.writerEntered.store(true);

        while (!control.readerEntered.load() && !control.stop.load()) {
            if (control.expired()) {
                return;
            }

            std::this_thread::yield();
        }

        std::uint64_t batches = 0;

        while (!control.stop.load()) {
            if (control.expired()) {
                return;
            }

            if (batches == maxWriterBatches) {
                control.exhaustOperations();
                return;
            }

            // Control publication occurs only after a burst. No tested access waits for its peer.
            // Alternate coarse groups so a scheduler handoff does not always leave pattern A.
            // These hints neither acknowledge a peer nor synchronize individual scalar accesses.
            const bool reversed = (batches / writerBatchesPerYield) % 2 != 0;
            const auto first = reversed ? patternA : patternB;
            const auto second = reversed ? patternB : patternA;

            for (std::uint64_t pair = 0; pair < writerPairsPerBatch; ++pair) {
                writer.store(first);
                writer.store(second);
            }

            control.writerBatches.store(++batches);

            if (writer.failed) {
                control.stop.store(true);
            }

            if (batches % writerBatchesPerYield == 0) {
                std::this_thread::yield();
            }
        }
    }

    template <typename T>
    void atomicityReader(PathAccess &reader, AtomicityControl &control, AtomicityCoverage &coverage,
                         std::uint64_t iterations) {
        control.readerEntered.store(true);

        // The first completed burst belongs to setup. Samples begin after this independent
        // progress acknowledgment; no pattern-specific demonstration is credited as coverage.
        while (control.writerBatches.load() == 0 && !control.stop.load()) {
            if (control.expired()) {
                return;
            }

            std::this_thread::yield();
        }

        AtomicityTotals totals;

        while (!control.stop.load()) {
            if (control.expired()) {
                return;
            }

            if (coverage.batches.size() == maxReaderBatches) {
                control.exhaustOperations();
                return;
            }

            coverage.activePhase = true;
            AtomicityBatch batch;
            batch.writerBefore = control.writerBatches.load();

            for (std::uint64_t sample = 0; sample < readerLoadsPerBatch; ++sample) {
                const auto value = reader.load();

                if (value == static_cast<T>(patternA)) {
                    ++batch.a;
                } else if (value == static_cast<T>(patternB)) {
                    ++batch.b;
                } else {
                    ++batch.invalid;
                }

                // Leave reads on both sides of each hint. This permits progress within the
                // bracket under constrained scheduling, without a peer/value acknowledgment.
                if ((sample + 1) % readerLoadsPerYield == 0 && sample + 1 < readerLoadsPerBatch) {
                    std::this_thread::yield();
                }
            }

            batch.writerAfter = control.writerBatches.load();
            coverage.batches.push_back(batch);
            totals.add(batch);

            // A final qualifying batch can cross the deadline while either worker is descheduled.
            // Retain its observations, but never turn that elapsed bound into success.
            if (control.expired()) {
                return;
            }

            if (reader.failed || totals.invalid != 0 || totals.covered(iterations)) {
                control.stop.store(true);
                return;
            }

            std::this_thread::yield();
        }
    }

    template <typename T>
    bool atomicity(Order order, Path writePath, Path readPath, std::uint64_t iterations) {
        Cell<T> cell;
        cell.value = static_cast<T>(patternA);
        PathAccess writer(cell.access(), writePath, order);
        PathAccess reader(cell.access(), readPath, order);
        Result result{"atomicity", sizeof(T) * 8, order, writePath, readPath, iterations};
        auto &coverage = result.coverage.emplace();
        coverage.batches.reserve(maxReaderBatches);
        AtomicityControl control;

        try {
            runWorkers([&] { atomicityWriter(writer, control); },
                       [&] { atomicityReader<T>(reader, control, coverage, iterations); }, [] {});
        } catch (const std::system_error &error) {
            // runWorkers joins an already-created peer before rethrowing a construction error.
            coverage.constructionFailed = true;
            std::cerr << "atomicity worker construction: " << error.what() << '\n';
        }

        // Joining is also part of the bounded case; the outer process guard handles a worker
        // that cannot be scheduled to observe stop. Every normally returning overrun is explicit.
        control.expired();
        coverage.writerEntered = control.writerEntered.load();
        coverage.readerEntered = control.readerEntered.load();
        coverage.writerBatches = control.writerBatches.load();
        coverage.timedOut = control.timedOut.load();
        coverage.operationBudgetExhausted = control.operationBudgetExhausted.load();
        const auto totals = coverage.totals();
        result.observations = totals.observations;
        result.forbidden = totals.invalid;
        result.outcomes = {{"a", totals.a}, {"b", totals.b}, {"invalid", totals.invalid}};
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

    template <typename Storage>
    bool rejectedAccess(const char *name, const Access &access, Order order, bool store,
                        Storage &storage) {
        const auto before = storage;
        std::uint64_t value = patternB;
        const bool accepted = store ? shared_scalar::checkedStore(access, order, patternB)
                                    : shared_scalar::checkedLoad(access, order, value);
        Result result{name, access.width, Order::Sequential, Path::Checked, Path::Checked, 1};
        result.admission = Admission{accepted, value == patternB, storage == before};
        result.observations = 1;
        result.forbidden = !result.admission->rejectedSafely();
        result.outcomes = {{"rejected", !accepted}, {"accepted", accepted}};
        return result.emit();
    }

    template <typename Storage>
    bool rejectedLoadAndStore(const char *loadName, const char *storeName, const Access &access,
                              Order order, Storage &storage) {
        bool passed = rejectedAccess(loadName, access, order, false, storage);
        passed = rejectedAccess(storeName, access, order, true, storage) && passed;
        return passed;
    }

    template <typename T> bool misalignedAuthority() {
        // The byte array is a real owner. Only byte pointers are formed, never a misaligned T
        // lvalue. The shim must reject alignment before its scalar cast/dereference is reached.
        alignas(sizeof(T)) std::array<std::uint8_t, sizeof(T) * 2> storage;
        storage.fill(0xa5);
        auto *address = storage.data() + 1;
        Access access{address, address, sizeof(T), sizeof(T) * 8, true, true};
        return rejectedLoadAndStore("authority-load-misaligned", "authority-store-misaligned",
                                    access, Order::Sequential, storage);
    }

    template <typename T> bool authority() {
        Cell<T> cell;
        cell.value = static_cast<T>(patternA);
        auto deniedRead = cell.access();
        deniedRead.readable = false;
        auto deniedWrite = cell.access();
        deniedWrite.writable = false;
        bool passed = rejectedAccess("authority-load-permission", deniedRead, Order::Sequential,
                                     false, cell.value);
        passed = rejectedAccess("authority-store-permission", deniedWrite, Order::Sequential, true,
                                cell.value) &&
                 passed;

        auto shortRange = cell.access();
        shortRange.extent = sizeof(T) - 1;
        passed = rejectedLoadAndStore("authority-load-extent", "authority-store-extent", shortRange,
                                      Order::Sequential, cell.value) &&
                 passed;
        Cell<T> otherIdentity;
        auto wrongIdentity = cell.access();
        wrongIdentity.identity = &otherIdentity.value;
        passed = rejectedLoadAndStore("authority-load-identity", "authority-store-identity",
                                      wrongIdentity, Order::Sequential, cell.value) &&
                 passed;
        passed = rejectedLoadAndStore("authority-load-order", "authority-store-order",
                                      cell.access(), Order::Unsupported, cell.value) &&
                 passed;

        auto nullAddress = cell.access();
        nullAddress.address = nullptr;
        nullAddress.identity = nullptr;
        passed = rejectedLoadAndStore("authority-load-null", "authority-store-null", nullAddress,
                                      Order::Sequential, cell.value) &&
                 passed;

        if constexpr (sizeof(T) > 1) {
            passed = misalignedAuthority<T>() && passed;
        }

        return passed;
    }

    bool unsupportedWidthAuthority() {
        // Even width 128 has enough aligned storage, so the unsupported-width guard is the
        // sole rejected admission condition. No 128-bit typed access or object is constructed.
        alignas(16) std::array<std::uint64_t, 2> storage{patternA, patternA};
        bool passed = true;

        for (const unsigned width : {0U, 1U, 24U, 128U}) {
            Access access{&storage[0], &storage[0], sizeof(storage), width, true, true};
            passed = rejectedLoadAndStore("authority-load-width", "authority-store-width", access,
                                          Order::Sequential, storage) &&
                     passed;
        }

        return passed;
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
        bool passed = unsupportedWidthAuthority();
        passed = scalarCases<std::uint8_t>(iterations) && passed;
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
