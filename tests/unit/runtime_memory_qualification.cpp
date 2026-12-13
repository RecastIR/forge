#include "runtime_memory_replay.h"
#include "runtime_service_state.h"

#include "../support/address_space_test_access.h"
#include "../support/native_injection.h"

#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/instance.h"
#include <forge/msvcrt_process.h>
#include <forge/process.h>
#include <forge/runtime.h>
#include <forge/service_signature.h>

#include <algorithm>
#include <array>
#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <iterator>
#include <new>
#include <optional>
#include <set>
#include <span>
#include <string>
#include <sys/resource.h>
#include <sys/stat.h>
#include <unistd.h>
#include <utility>

// Independent qualification of guest-memory transactions: counted allocation-failure sweeps,
// versioned traces replayed on the reference model and the runtime, and seeded property
// sequences. docs/testing.md describes the trace format and how to reproduce a failure.
namespace {
    using namespace forge::test;
    using forge::runtime::AddressSpace;

    [[noreturn]] void requirementFailed(const char *expression, int line) {
        std::fprintf(stderr, "runtime_memory_qualification.cpp:%d: %s\n", line, expression);
        std::abort();
    }

// The branch stays at the call site, so the static analyzer sees each requirement as a guard.
#define REQUIRE(...) ((__VA_ARGS__) ? void() : requirementFailed(#__VA_ARGS__, __LINE__))

    constexpr uint64_t imageBase = 0x140000000, page = 0x1000;
    constexpr uint32_t r = FORGE_RT_READ, rw = FORGE_RT_READ | FORGE_RT_WRITE;
    constexpr uint32_t unrestricted = rw | FORGE_RT_EXECUTE;

    constexpr const char *fixturePath = "C:\\qualification\\fixture.exe";
    constexpr const char *fixtureArgument = "an-argument-longer-than-the-small-string-capacity";
    constexpr const char *fixtureVariable = "FORGE_QUALIFICATION=a-long-environment-value";

    // Values set before each swept call, outside the counted window. A call may change one only
    // as its documented result says.
    constexpr forge_rt_memory_fault faultSentinel{0xfa017fa017fa017f, 0xa5a5a5a5, 0x5a5a5a5a};
    constexpr uint64_t outputSentinel = 0x0a7e0a7e0a7e0a7e;
    constexpr uint32_t errorSentinel = 0x5e7e1a57;
    constexpr int32_t errnoSentinel = 0x5e7e;

    // The data section's template: a position-dependent pattern, so that an output written
    // too early, or a copy from the wrong source, differs from the pristine bytes.
    uint8_t dataPattern(uint64_t offset) { return static_cast<uint8_t>(offset * 7 + 0x35); }

    std::vector<uint8_t> dataBytes(uint64_t offset, size_t size) {
        std::vector<uint8_t> bytes(size);

        for (size_t i = 0; i < size; ++i) {
            bytes[i] = dataPattern(offset + i);
        }

        return bytes;
    }

    // The result of one swept call: its status, the values it reports and its fault record. It
    // has a fixed size, so recording it allocates nothing inside the counted window.
    struct Observed {
        forge_rt_status status = FORGE_RT_OK;
        std::array<uint64_t, 2> values{};
        std::array<uint64_t, 3> fault{faultSentinel.address, faultSentinel.access,
                                      faultSentinel.reason};

        bool operator==(const Observed &) const = default;
    };

    std::array<uint64_t, 3> faultOf(const forge_rt_memory_fault &fault) {
        return {fault.address, fault.access, fault.reason};
    }

    struct Attempt {
        Observed observed;
        uint64_t attempts = 0;
        bool consumed = false;
        std::vector<AllocationRecord> records;
    };

    // One call in a counted window, with the allocation of this ordinal failing unless the
    // ordinal is zero. The records are taken as the call returns, before any cleanup by the
    // caller, so they show which blocks the failure itself released.
    template <typename Call> Attempt counted(uint64_t ordinal, Call &&call) {
        Attempt attempt;
        startRecording();
        resetAllocationCount();
        failAllocation(ordinal);
        attempt.observed = call();
        attempt.consumed = ordinal != 0 && !injectionPending();
        failAllocation(0);
        attempt.attempts = allocationCount();
        pauseRecording();
        attempt.records = recordedAllocations();
        return attempt;
    }

    std::set<uint64_t> backingIdentities(const AddressSpace &space) {
        std::set<uint64_t> identities;

        for (const auto &backing : space.backings()) {
            identities.insert(backing.id.value);
        }

        return identities;
    }

    // Native acquisitions made before the failing ordinal that were still live when the
    // failure returned.
    bool releasedBefore(const Attempt &attempt, const std::vector<uint64_t> &native,
                        uint64_t ordinal) {
        return std::ranges::all_of(native, [&](uint64_t acquired) {
            return acquired >= ordinal || acquired > attempt.records.size() ||
                   attempt.records[acquired - 1].released;
        });
    }

    void report(const char *name, uint64_t points, const std::vector<uint64_t> &native) {
        std::printf("sweep %s: %" PRIu64 " allocation points, native at", name, points);

        for (const auto acquired : native) {
            std::printf(" %" PRIu64, acquired);
        }

        std::printf("%s\n", native.empty() ? " none" : "");
    }

    // One artifact for every transaction outside the model's domain: an immutable header, a
    // writable data section holding the data pattern, an import table with a function and a CRT
    // data slot, and the services the sweeps call. Its process parameters exceed the
    // small-string size.
    struct Fixture {
        std::array<uint8_t, 0x400> headers{};
        std::vector<uint8_t> data = dataBytes(0, 0x3000);
        forge_rt_fragment fragment{0, 0x3000, data.data()};
        std::array<forge_rt_backing, 3> backings{};
        std::array<forge_rt_region_template, 3> rows{};
        std::array<forge_rt_section_protection, 2> sections{};
        forge_rt_function_import function{0x4000, {"kernel32.dll", "GetCommandLineA"}};
        forge_rt_data_import slot{0x4008, FORGE_RT_CRT_ACMDLN};
        std::array<forge_rt_import, 12> imports{{{"msvcrt.dll", "_stricmp"},
                                                 {"msvcrt.dll", "__iob_func"},
                                                 {"msvcrt.dll", "memcpy"},
                                                 {"msvcrt.dll", "fwrite"},
                                                 {"msvcrt.dll", "__getmainargs"},
                                                 {"msvcrt.dll", "malloc"},
                                                 {"msvcrt.dll", "free"},
                                                 {"kernel32.dll", "GetStartupInfoA"},
                                                 {"kernel32.dll", "GetStartupInfoW"},
                                                 {"kernel32.dll", "InitializeCriticalSection"},
                                                 {"kernel32.dll", "DeleteCriticalSection"},
                                                 {"kernel32.dll", "GetCommandLineA"}}};
        std::array<const char *, 1> arguments{fixtureArgument};
        std::array<const char *, 1> environment{fixtureVariable};
        forge_rt_process_startup startup{fixturePath, arguments.size(), arguments.data(),
                                         environment.size(), environment.data()};
        forge_rt_query_header_artifact header{};

        explicit Fixture(void (*entry)(forge_rt_execution *)) {
            headers.fill(0x4d);
            backings = {{{headers.size(), headers.data(), nullptr, 0},
                         {0x3000, nullptr, &fragment, 1},
                         {0x10, nullptr, nullptr, 0}}};
            rows = {{{imageBase, headers.size(), 0, 0, r},
                     {imageBase + page, 0x3000, 1, 0, rw},
                     {imageBase + 0x4000, 0x10, 2, 0, r}}};
            sections = {{{0x1000, 0x3000, rw}, {0x4000, 0x1000, r}}};
            const forge_rt_artifact descriptor{
                7,           imageBase,       0x5000,          0,
                0,           backings.data(), backings.size(), rows.data(),
                rows.size(), imports.data(),  imports.size(),  entry};
            header = {{{{{{descriptor, "fixture.exe"}, &slot, 1}, &function, 1}, 3},
                       sections.data(),
                       sections.size()},
                      static_cast<uint32_t>(headers.size())};
        }

        Fixture(const Fixture &) = delete;
        Fixture &operator=(const Fixture &) = delete;

        const forge_rt_artifact *artifact() const {
            return &header.protection.pe.functions.crt.named.artifact;
        }
    };

    // Registration captures the standard handles. Capture a temporary regular file, which the
    // CRT streams support, so that the stream sweeps write nothing to the test log.
    std::FILE *descriptorSink() {
        static std::FILE *const sink = std::tmpfile();
        REQUIRE(sink);
        return sink;
    }

    // The bytes written to the sink through every captured handle so far.
    uint64_t sinkBytes() {
        struct stat info{};
        REQUIRE(fstat(fileno(descriptorSink()), &info) == 0);
        return static_cast<uint64_t>(info.st_size);
    }

    // Lower the descriptor soft limit so that exactly budget further duplicates of the
    // standard handles succeed, and probe that it does. Allocates nothing. Returns the limit
    // to restore.
    rlimit admitDuplicates(size_t budget) {
        rlimit previous{};
        REQUIRE(getrlimit(RLIMIT_NOFILE, &previous) == 0);
        int limit = 3;

        for (size_t vacant = 0;; ++limit) {
            if (fcntl(limit, F_GETFD) == -1 && vacant++ == budget) {
                break;
            }
        }

        const rlimit lowered{static_cast<rlim_t>(limit), previous.rlim_max};
        REQUIRE(setrlimit(RLIMIT_NOFILE, &lowered) == 0);
        std::array<int, 3> held{};
        size_t admitted = 0;

        while (admitted < 3 && (held[admitted] = fcntl(1, F_DUPFD_CLOEXEC, 3)) >= 0) {
            ++admitted;
        }

        for (const auto descriptor : std::span(held).first(admitted)) {
            REQUIRE(close(descriptor) == 0);
        }

        REQUIRE(admitted == budget);
        return previous;
    }

    // With a budget, registration runs with descriptors for only that many captures.
    forge_rt_status registerQuietly(forge_rt_process *process, const Fixture &fixture,
                                    std::optional<size_t> budget = {}) {
        const int captured = fileno(descriptorSink());
        const int out = dup(1), error = dup(2);
        REQUIRE(captured >= 0 && out >= 0 && error >= 0);
        REQUIRE(dup2(captured, 1) == 1 && dup2(captured, 2) == 2);
        const auto previous = budget ? std::optional(admitDuplicates(*budget)) : std::nullopt;

        const auto status =
            forge_rt_process_register_with_startup(process, fixture.artifact(), &fixture.startup);

        if (previous) {
            REQUIRE(setrlimit(RLIMIT_NOFILE, &*previous) == 0);
        }

        REQUIRE(dup2(out, 1) == 1 && dup2(error, 2) == 2);
        REQUIRE(close(out) == 0 && close(error) == 0);
        return status;
    }

    void returnToHost(forge_rt_execution *execution) {
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
    }

    // One occurrence of the fixture, run to completion and destroyed. A balanced occurrence
    // releases every allocation it made by then. A reference run keeps results the harness
    // allocated, so it is not balanced.
    void runOccurrence(void (*entry)(forge_rt_execution *), bool balanced = true) {
        const Fixture fixture(entry);
        const auto baseline = liveAllocations();
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        REQUIRE(registerQuietly(process, fixture) == FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process, nullptr, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == FORGE_RT_RETURNED && result.value == 42);
        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
        stopRecording();
        REQUIRE(!balanced || liveAllocations() == baseline);
    }

    // Managed registration: the image, parameters, CRT streams, import addresses, data slots
    // and the stack slot, published as one transaction at the process handle.
    struct RegistrationSweep {
        const Fixture *fixture = nullptr;
        const std::vector<AllocationRecord> *records = nullptr;
        std::vector<uint64_t> native;
        // The reference occurrence's state at entry, in the form compared across occurrences.
        std::optional<ServiceState> reference;
    } registration;

    // The fixture's descriptor as the reference model declares an image.
    ModelImage modelImage(const Fixture &fixture) {
        ModelImage image;
        image.version = 7;
        image.size = 0x5000;
        image.sizeOfHeaders = static_cast<uint32_t>(fixture.headers.size());

        for (const auto &section : fixture.sections) {
            image.sections.push_back({section.rva, section.size, section.attributes});
        }

        for (const auto &backing : fixture.backings) {
            ModelTemplate source{backing.size, backing.immutableBytes != nullptr,
                                 std::vector<uint8_t>(backing.size)};

            if (backing.immutableBytes) {
                std::memcpy(source.initial.data(), backing.immutableBytes, backing.size);
            }

            for (const auto &fragment : std::span(backing.fragments, backing.fragmentCount)) {
                std::memcpy(source.initial.data() + fragment.offset, fragment.bytes, fragment.size);
            }

            image.templates.push_back(std::move(source));
        }

        for (const auto &row : fixture.rows) {
            REQUIRE(row.backing < fixture.backings.size());
            image.rows.push_back({row.start - imageBase, row.size,
                                  static_cast<uint32_t>(row.backing), row.offset, row.permissions});
        }

        return image;
    }

    // The records of one allocation and of the storage it lends.
    ModelRecords recordsOf(const ModelRecords &records, uint64_t id) {
        ModelRecords selected;
        std::set<uint64_t> lent;

        for (const auto &allocation : records.allocations) {
            if (allocation[0] == id) {
                selected.allocations.push_back(allocation);
            }
        }

        for (const auto &backing : records.backings) {
            if (backing[1] == id) {
                selected.backings.push_back(backing);
                lent.insert(backing[0]);
            }
        }

        std::ranges::copy_if(records.views, std::back_inserter(selected.views),
                             [&](const ModelView &view) { return lent.contains(view.backing); });
        std::ranges::copy_if(records.runs, std::back_inserter(selected.runs),
                             [&](const ModelRun &run) { return run.allocation == id; });
        return selected;
    }

    // The reference registration, checked independently: the image's identities, placement,
    // views and page state as the model publishes the descriptor, every Windows-state
    // allocation present, and an account equal to the committed bytes of every run.
    void requireRegisteredImage(const ModelRecords &records) {
        MemoryModel model;
        REQUIRE(model.publishImage(imageBase, modelImage(*registration.fixture)));
        const auto expected = model.records();
        REQUIRE(expected.allocations.size() == 1);
        const auto image = recordsOf(records, expected.allocations[0][0]);

        if (image != recordsOf(expected, expected.allocations[0][0])) {
            std::fprintf(stderr, "registered image differs\nmodel:\n%sruntime:\n%s",
                         describe(expected).c_str(), describe(image).c_str());
            std::abort();
        }

        for (const auto kind : {ModelKind::Parameters, ModelKind::Streams, ModelKind::Imports}) {
            REQUIRE(std::ranges::count(records.allocations, static_cast<uint64_t>(kind),
                                       [](const auto &allocation) { return allocation[3]; }) == 1);
        }

        uint64_t committed = 0;

        for (const auto &run : records.runs) {
            if (run.commitment == static_cast<uint8_t>(ModelCommitment::Committed)) {
                committed += run.last - run.first + 1;
            }
        }

        REQUIRE(records.committed == committed);
    }

    // A retried or repeated registration publishes the reference state, with identities
    // restarting at one, and enters on a fresh stack that holds only the return marker.
    void requireFreshOccurrence(forge_rt_execution *execution) {
        constexpr size_t returnOffset = FORGE_RT_ENTRY_RSP - FORGE_RT_STACK_BASE;
        uint64_t marker = 0;
        std::memcpy(&marker, execution->stackBytes + returnOffset, sizeof(marker));
        REQUIRE(registration.reference.has_value());
        const auto state = normalized(captureState(execution, 0));

        if (state != *registration.reference) {
            std::fprintf(stderr, "occurrence differs from the reference registration: %s\n",
                         describeDifference(*registration.reference, state).c_str());
            std::abort();
        }

        REQUIRE(marker == FORGE_RT_RETURN_MARKER);

        for (size_t offset = 0; offset < FORGE_RT_STACK_SIZE; ++offset) {
            const bool returnSlot = offset - returnOffset < sizeof(marker);
            REQUIRE(execution->stackMarks[offset] ==
                    (returnSlot ? FORGE_RT_MARK_RETURN : FORGE_RT_MARK_UNINITIALIZED));
        }
    }

    void inspectRegistration(forge_rt_execution *execution) {
        const auto &space = execution->instance->addressSpace;

        if (registration.records) {
            registration.native = nativeAcquisitions(space, {}, *registration.records);
            const auto state = captureState(execution, 0);
            requireRegisteredImage(state.records);
            registration.reference = normalized(state);
        }

        requireFreshOccurrence(execution);
        returnToHost(execution);
    }

    // The open descriptors below the soft limit, or below 1024 when it is higher, by probing
    // each one. Registration duplicates the standard handles to the lowest free descriptors.
    std::set<int> openDescriptors() {
        rlimit limit{};
        REQUIRE(getrlimit(RLIMIT_NOFILE, &limit) == 0);
        const auto end = static_cast<int>(std::min<rlim_t>(limit.rlim_cur, 1024));
        std::set<int> open;

        for (int descriptor = 0; descriptor < end; ++descriptor) {
            if (fcntl(descriptor, F_GETFD) != -1) {
                open.insert(descriptor);
            }
        }

        return open;
    }

    forge_rt_process_state stateOf(forge_rt_process *process) {
        forge_rt_process_state state = 0;
        REQUIRE(forge_rt_process_get_state(process, &state) == FORGE_RT_OK);
        return state;
    }

    // A handle without a published occurrence refuses to run and leaves the result alone.
    bool refusesToRun(forge_rt_process *process) {
        constexpr forge_rt_process_result untouched{UINT32_MAX, FORGE_RT_OK, outputSentinel,
                                                    faultSentinel, UINT32_MAX};
        auto result = untouched;
        const auto status = forge_rt_process_run(process, nullptr, &result);
        return status == FORGE_RT_INVALID_STATE && result.kind == untouched.kind &&
               result.value == untouched.value && result.fault == untouched.fault &&
               result.memory.address == untouched.memory.address;
    }

    // One registration with this ordinal failing, then the retry and the run when retry is
    // set, or retirement of the failed occurrence alone. Returns the allocations counted.
    uint64_t registerOnce(const Fixture &fixture, uint64_t ordinal, uint64_t points, bool retry) {
        const auto descriptors = openDescriptors();
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        const auto attempt =
            counted(ordinal, [&] { return Observed{registerQuietly(process, fixture)}; });
        const bool reached = ordinal != 0 && ordinal <= points;
        REQUIRE(attempt.consumed == reached);

        if (reached) {
            // A failed registration publishes nothing at the handle, which stays retryable and
            // refuses to run. Every block and descriptor the attempt acquired, native or
            // bookkeeping, is released before it returns.
            REQUIRE(attempt.observed.status == FORGE_RT_RESOURCE_EXHAUSTED);
            REQUIRE(stateOf(process) == FORGE_RT_PROCESS_CREATED);
            REQUIRE(std::ranges::all_of(attempt.records, [](const AllocationRecord &record) {
                return !record.block || record.released;
            }));
            REQUIRE(openDescriptors() == descriptors);
            REQUIRE(refusesToRun(process) && stateOf(process) == FORGE_RT_PROCESS_CREATED);
        } else {
            REQUIRE(attempt.observed.status == FORGE_RT_OK);
        }

        registration.records = ordinal == 0 ? &attempt.records : nullptr;

        if (retry) {
            if (reached) {
                REQUIRE(registerQuietly(process, fixture) == FORGE_RT_OK);
            }

            // Run retires the captured descriptors before it reports completion.
            forge_rt_process_result result{};
            REQUIRE(forge_rt_process_run(process, nullptr, &result) == FORGE_RT_OK &&
                    result.value == 42);
            REQUIRE(openDescriptors() == descriptors);
        }

        registration.records = nullptr;
        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
        REQUIRE(openDescriptors() == descriptors);
        stopRecording();
        return attempt.attempts;
    }

    void sweepRegistration() {
        const Fixture fixture(inspectRegistration);
        registration.fixture = &fixture;
        const auto points = registerOnce(fixture, 0, 0, true);
        REQUIRE(points > 0);

        for (uint64_t ordinal = 1; ordinal <= points + 1; ++ordinal) {
            for (const bool retry : {true, false}) {
                const auto baseline = liveAllocations();
                REQUIRE(registerOnce(fixture, ordinal, points, retry) ==
                        (ordinal <= points ? ordinal : points));
                REQUIRE(liveAllocations() == baseline);
            }
        }

        report("managed registration", points, registration.native);
    }

    // A service transaction inside a managed occurrence. Prepare runs uncounted; call is the
    // swept transaction. Succeeded establishes a successful call independently: it derives the
    // expected state from the state before the call and the call's declared effects, and
    // returns the first difference from the state after it, or an empty string.
    using SuccessCheck = std::string (*)(const ServiceState &before, const ServiceState &after,
                                         const Observed &observed, forge_rt_execution *execution);

    // A documented result of a reached failure. An ordinary Windows failure publishes its own
    // result, which intended applies to the expected state. An internal failure intends none.
    struct Failure {
        Observed observed;
        void (*intended)(ServiceState &expected, forge_rt_execution *execution) = nullptr;
    };

    struct ServiceCase {
        const char *name;
        void (*prepare)(forge_rt_execution *);
        Observed (*call)(forge_rt_execution *);
        SuccessCheck succeeded;
        std::vector<Failure> failures;
        bool infallible = false;
    };

    struct ServiceSweep {
        const ServiceCase *service = nullptr;
        uint64_t ordinal = 0;
        uint64_t points = 0;
        Observed reference;
        // The reference occurrence's states, in the form compared across occurrences.
        std::optional<ServiceState> referenceBefore, referenceAfter;
        std::vector<uint64_t> native;
    } active;

    void requireState(const char *phase, const ServiceState &expected, const ServiceState &actual) {
        if (expected == actual) {
            return;
        }

        std::fprintf(stderr, "sweep %s, ordinal %" PRIu64 ", %s: %s\n", active.service->name,
                     active.ordinal, phase, describeDifference(expected, actual).c_str());
        std::abort();
    }

    void requireSuccess(const std::string &failure) {
        if (failure.empty()) {
            return;
        }

        std::fprintf(stderr, "sweep %s, ordinal %" PRIu64 ", success: %s\n", active.service->name,
                     active.ordinal, failure.c_str());
        std::abort();
    }

    // The last error and errno a call may change only as documented. The host outputs and the
    // fault record start at their sentinels inside each call.
    void armSentinels(forge_rt_execution *execution) {
        REQUIRE(forge_rt_set_last_error(execution->instance, execution->thread, errorSentinel) ==
                FORGE_RT_OK);
        execution->instance->windows->crtErrno = errnoSentinel;
    }

    void sweepService(forge_rt_execution *execution) {
        const auto &service = *active.service;
        const auto &space = execution->instance->addressSpace;
        const auto origin = sinkBytes();
        const auto observe = [&] { return captureState(execution, sinkBytes() - origin); };

        if (service.prepare) {
            service.prepare(execution);
        }

        armSentinels(execution);
        const auto before = observe();
        const auto identities = backingIdentities(space);
        const auto attempt = counted(active.ordinal, [&] { return service.call(execution); });
        const auto after = observe();

        if (active.ordinal == 0) {
            active.points = attempt.attempts;
            active.native = nativeAcquisitions(space, identities, attempt.records);

            if (service.infallible != (active.points == 0)) {
                std::fprintf(stderr, "sweep %s: %" PRIu64 " allocation points, status %d\n",
                             service.name, active.points, attempt.observed.status);
            }

            // The reference itself must succeed, so a failing reference cannot qualify a retry
            // that fails the same way.
            REQUIRE(service.infallible == (active.points == 0));
            requireSuccess(service.succeeded(before, after, attempt.observed, execution));
            active.reference = attempt.observed;
            active.referenceBefore = normalized(before);
            active.referenceAfter = normalized(after);
            returnToHost(execution);
            return;
        }

        // Ordinal 0 established the reference before any later ordinal runs.
        REQUIRE(active.referenceBefore && active.referenceAfter);
        const auto &referenceBefore = *active.referenceBefore;
        const auto &referenceAfter = *active.referenceAfter;

        const bool reached = active.ordinal <= active.points;
        REQUIRE(attempt.consumed == reached);
        requireState("before the call", referenceBefore, normalized(before));

        if (!reached) {
            REQUIRE(attempt.observed == active.reference);
            requireSuccess(service.succeeded(before, after, attempt.observed, execution));
            requireState("after the unreached ordinal", referenceAfter, normalized(after));
            returnToHost(execution);
            return;
        }

        // A reached failure has a documented result and changes nothing beyond what that
        // result intends, and its native acquisitions are released when it returns.
        const auto failure =
            std::ranges::find(service.failures, attempt.observed, &Failure::observed);
        REQUIRE(failure != service.failures.end());
        auto expected = before;

        if (failure->intended) {
            failure->intended(expected, execution);
        }

        requireState("after the failure", expected, after);
        REQUIRE(releasedBefore(attempt, active.native, active.ordinal));

        // With the intended effects back at their sentinels, a retry in the same occurrence
        // reaches the reference's result and state.
        armSentinels(execution);
        requireState("before the retry", before, observe());
        REQUIRE(service.call(execution) == active.reference);
        requireState("after the retry", referenceAfter, normalized(observe()));
        returnToHost(execution);
    }

    void sweepServiceCase(const ServiceCase &service) {
        active = {};
        active.service = &service;
        runOccurrence(sweepService, false);

        for (uint64_t ordinal = 1; ordinal <= active.points + 1; ++ordinal) {
            active.ordinal = ordinal;
            runOccurrence(sweepService);
        }

        report(service.name, active.points, active.native);
    }

    forge_rt_invocation_token invocationOf(forge_rt_execution *execution) {
        forge_rt_invocation_token token = 0;
        REQUIRE(forge_rt_current_invocation(execution->instance, execution->thread, &token) ==
                FORGE_RT_OK);
        return token;
    }

    // Little-endian scalars and guest strings in a captured state.
    uint64_t get(const ServiceState &state, uint64_t address, size_t size) {
        const auto bytes = load(state, address, size);
        REQUIRE(bytes.has_value());
        uint64_t value = 0;

        for (size_t i = 0; i < size; ++i) {
            value |= uint64_t{(*bytes)[i]} << (8 * i);
        }

        return value;
    }

    void put(ServiceState &state, uint64_t address, uint64_t value, size_t size) {
        std::vector<uint8_t> bytes(size);

        for (size_t i = 0; i < size; ++i) {
            bytes[i] = static_cast<uint8_t>(value >> (8 * i));
        }

        REQUIRE(store(state, address, bytes));
    }

    std::string text(const ServiceState &state, uint64_t address, size_t unit) {
        std::string value;

        for (uint64_t at = address;; at += unit) {
            const auto character = get(state, at, unit);

            if (character == 0) {
                return value;
            }

            value += static_cast<char>(character);
        }
    }

    std::string mismatch(const char *what, uint64_t expected, uint64_t actual) {
        return std::string(what) + ": " + std::to_string(expected) + " expected, " +
               std::to_string(actual) + " actual";
    }

    std::string differs(const ServiceState &expected, const ServiceState &after) {
        return expected == after ? std::string{} : describeDifference(expected, after);
    }

    // Legacy MSVCRT's x64 FILE layout and the buffer a stream acquires on its first write, which
    // _IOMYBUF marks as the CRT's own.
    constexpr uint64_t fileSize = 48, filePtr = 0, fileCount = 8, fileBase = 16, fileFlags = 24,
                       fileCapacity = 36, streamBuffer = 4096, crtBuffer = 8;
    constexpr uint64_t streamSource = imageBase + page, streamBytes = 16;

    uint64_t standardStreams(forge_rt_execution *execution) {
        uint64_t base = 0;
        REQUIRE(forge_rt_msvcrt_iob_func(execution->instance, execution->thread, &base) ==
                FORGE_RT_OK);
        return base;
    }

    Observed writeStdout(forge_rt_execution *execution) {
        const auto stream = standardStreams(execution) + fileSize;
        uint64_t elements = 73;
        auto fault = faultSentinel;
        const auto status =
            forge_rt_msvcrt_fwrite(execution->instance, execution->thread, streamSource, 1,
                                   streamBytes, stream, &elements, &fault);
        return {status, {elements}, faultOf(fault)};
    }

    // The first short write to stdout publishes a 4 KiB buffer at the lowest vacancy, keeps the
    // bytes there and leaves the descriptor untouched until the buffer is flushed.
    std::string stdoutBuffered(const ServiceState &before, const ServiceState &after,
                               const Observed &observed, forge_rt_execution *execution) {
        if (observed != Observed{FORGE_RT_OK, {streamBytes}}) {
            return mismatch("elements", streamBytes, observed.values[0]);
        }

        auto expected = before;
        const auto buffer = firstFit(before.records, streamBuffer, 16, 65536);
        auto adopted = adoptAllocation(
            expected, after, {ModelKind::Streams, buffer, streamBuffer, r, unrestricted, false});

        if (!adopted.empty()) {
            return adopted;
        }

        const auto file = standardStreams(execution) + fileSize;
        REQUIRE(store(expected, buffer, dataBytes(streamSource - imageBase - page, streamBytes)));
        put(expected, file + filePtr, buffer + streamBytes, 8);
        put(expected, file + fileCount, streamBuffer - streamBytes, 4);
        put(expected, file + fileBase, buffer, 8);
        put(expected, file + fileFlags, get(before, file + fileFlags, 4) | crtBuffer, 4);
        put(expected, file + fileCapacity, streamBuffer, 4);
        return differs(expected, after);
    }

    constexpr uint64_t argcOutput = imageBase + page, argvOutput = imageBase + 2 * page,
                       envpOutput = imageBase + 3 * page;

    Observed mainArguments(forge_rt_execution *execution) {
        int32_t result = 71;
        auto fault = faultSentinel;
        const auto status =
            forge_rt_msvcrt_getmainargs(execution->instance, execution->thread, argcOutput,
                                        argvOutput, envpOutput, 0, 0, &result, &fault);
        return {status, {static_cast<uint32_t>(result)}, faultOf(fault)};
    }

    // A fresh heap vector holds argv[0], argv[1], a null and both strings. The environment
    // output is the __initenv table, which lists the fixture's variable.
    std::string argumentsPublished(const ServiceState &before, const ServiceState &after,
                                   const Observed &observed, forge_rt_execution *execution) {
        if (observed != Observed{FORGE_RT_OK, {0}}) {
            return mismatch("result", 0, observed.values[0]);
        }

        const std::string strings[]{fixturePath, fixtureArgument};
        const uint64_t table = (std::size(strings) + 1) * 8;
        const auto size = table + strings[0].size() + 1 + strings[1].size() + 1;
        const auto block = firstFit(before.records, size, 16, before.heapHint);
        auto expected = before;
        auto adopted = adoptAllocation(expected, after,
                                       {ModelKind::Heap, block, size, rw, unrestricted, true});

        if (!adopted.empty()) {
            return adopted;
        }

        std::vector<uint8_t> vector(size);
        uint64_t cursor = table;

        for (size_t i = 0; i < std::size(strings); ++i) {
            const auto pointer = block + cursor;
            std::memcpy(vector.data() + i * 8, &pointer, sizeof(pointer));
            std::memcpy(vector.data() + cursor, strings[i].c_str(), strings[i].size() + 1);
            cursor += strings[i].size() + 1;
        }

        REQUIRE(store(expected, block, vector));
        expected.heapUsage += size + 256;
        expected.heapHint = (block + size + 15) & ~uint64_t{15};
        expected.heapBlocks.push_back({block, size});
        std::ranges::sort(expected.heapBlocks);

        // The fixture imports __getmainargs, so registration bound the CRT parameters.
        const auto &crt = execution->instance->windows->crt;
        REQUIRE(crt.has_value());
        const auto environment = get(before, crt->dataAddress(FORGE_RT_CRT_INITENV), 8);

        if (text(before, get(before, environment, 8), 1) != fixtureVariable ||
            get(before, environment + 8, 8) != 0) {
            return "the environment table does not list the fixture's variable";
        }

        put(expected, argcOutput, std::size(strings), 4);
        put(expected, argvOutput, block, 8);
        put(expected, envpOutput, environment, 8);
        return differs(expected, after);
    }

    // The ordinary heap failure publishes -1 and ENOMEM through the errno cell.
    void heapExhausted(ServiceState &expected, forge_rt_execution *execution) {
        uint64_t cell = 0;
        REQUIRE(forge_rt_msvcrt_errno(execution->instance, execution->thread, &cell) ==
                FORGE_RT_OK);
        expected.crtErrno = 12;
        put(expected, cell, 12, 4);
    }

    constexpr uint64_t startupOutput = imageBase + 2 * page + 0x100, startupSize = 104;

    template <bool ansi> Observed startupInformation(forge_rt_execution *execution) {
        auto fault = faultSentinel;
        const auto call = ansi ? forge_rt_get_startup_info_a : forge_rt_get_startup_info_w;
        const auto status = call(execution->instance, execution->thread, startupOutput, &fault);
        return {status, {}, faultOf(fault)};
    }

    // STARTUPINFO without STARTF_USESTDHANDLES: cb, the three string pointers, a zero window
    // and reserved field, and for the ANSI view three INVALID_HANDLE_VALUE handles. The holes
    // at 4 and 68, and the wide view's handles, keep their bytes.
    template <bool ansi>
    std::string startupPublished(const ServiceState &before, const ServiceState &after,
                                 const Observed &observed, forge_rt_execution *) {
        if (observed != Observed{}) {
            return mismatch("status", FORGE_RT_OK, observed.status);
        }

        // The runtime places the strings. Each published pointer must reach its text.
        const size_t unit = ansi ? 1 : 2;
        const auto shell = get(after, startupOutput + 8, 8);
        const auto desktop = get(after, startupOutput + 16, 8);
        const auto title = get(after, startupOutput + 24, 8);

        if (text(before, shell, unit) != "" || text(before, desktop, unit) != "winsta0\\default" ||
            text(before, title, unit) != fixturePath) {
            return "a startup string pointer does not reach its text";
        }

        auto expected = before;
        put(expected, startupOutput, startupSize, 4);
        put(expected, startupOutput + 8, shell, 8);
        put(expected, startupOutput + 16, desktop, 8);
        put(expected, startupOutput + 24, title, 8);
        REQUIRE(store(expected, startupOutput + 32, std::vector<uint8_t>(36)));
        put(expected, startupOutput + 72, 0, 8);

        if (ansi) {
            REQUIRE(store(expected, startupOutput + 80, std::vector<uint8_t>(24, 0xff)));
        }

        return differs(expected, after);
    }

    constexpr uint64_t sectionAddress = imageBase + 3 * page + 0x40, sectionSize = 40;

    Observed initializeSection(forge_rt_execution *execution) {
        auto fault = faultSentinel;
        const auto status = forge_rt_initialize_critical_section(
            execution->instance, execution->thread, sectionAddress, &fault);
        return {status, {}, faultOf(fault)};
    }

    void initializedSection(forge_rt_execution *execution) {
        REQUIRE(initializeSection(execution).status == FORGE_RT_OK);
    }

    std::string sectionInitialized(const ServiceState &before, const ServiceState &after,
                                   const Observed &observed, forge_rt_execution *) {
        if (observed != Observed{}) {
            return mismatch("status", FORGE_RT_OK, observed.status);
        }

        auto expected = before;
        REQUIRE(store(expected, sectionAddress, std::vector<uint8_t>(sectionSize)));
        expected.criticalSections.push_back({sectionAddress, 0, 0});
        std::ranges::sort(expected.criticalSections);
        return differs(expected, after);
    }

    Observed deleteSection(forge_rt_execution *execution) {
        auto fault = faultSentinel;
        const auto status = forge_rt_delete_critical_section(execution->instance, execution->thread,
                                                             sectionAddress, &fault);
        return {status, {}, faultOf(fault)};
    }

    // Deletion removes the record and leaves the guest bytes as they are.
    std::string sectionDeleted(const ServiceState &before, const ServiceState &after,
                               const Observed &observed, forge_rt_execution *) {
        const std::array<uint64_t, 3> record{sectionAddress, 0, 0};
        auto expected = before;

        if (observed != Observed{} || std::erase(expected.criticalSections, record) != 1) {
            return "the initialized section was not deleted";
        }

        return differs(expected, after);
    }

    // A guest-to-guest copy that crosses into a pristine page realizes the destination.
    constexpr uint64_t copyDestination = imageBase + 2 * page - 8,
                       copySource = imageBase + 3 * page, copySize = 16;

    Observed copyGuest(forge_rt_execution *execution) {
        uint64_t result = outputSentinel;
        auto fault = faultSentinel;
        const auto status =
            forge_rt_msvcrt_memcpy(execution->instance, execution->thread, copyDestination,
                                   copySource, copySize, &result, &fault);
        return {status, {result}, faultOf(fault)};
    }

    std::string copied(const ServiceState &before, const ServiceState &after,
                       const Observed &observed, forge_rt_execution *) {
        if (observed != Observed{FORGE_RT_OK, {copyDestination}}) {
            return mismatch("result", copyDestination, observed.values[0]);
        }

        auto expected = before;
        REQUIRE(
            store(expected, copyDestination, dataBytes(copySource - imageBase - page, copySize)));
        return differs(expected, after);
    }

    // A checked read through the managed invocation. Reads never realize.
    Observed readImage(forge_rt_execution *execution) {
        uint64_t value = outputSentinel;
        auto fault = faultSentinel;
        const auto status =
            forge_rt_read_guest(execution->instance, execution->thread, invocationOf(execution),
                                imageBase + page, sizeof(value), &value, sizeof(value), &fault);
        return {status, {value}, faultOf(fault)};
    }

    std::string readTemplate(const ServiceState &before, const ServiceState &after,
                             const Observed &observed, forge_rt_execution *) {
        const auto bytes = dataBytes(0, 8);
        uint64_t value = 0;
        std::memcpy(&value, bytes.data(), sizeof(value));

        if (observed != Observed{FORGE_RT_OK, {value}}) {
            return mismatch("value", value, observed.values[0]);
        }

        return differs(before, after);
    }

    // The seeded errno bytes are "~^" and a NUL. A null peer permits precisely
    // the four-byte replacement, even when that changes the other input.
    template <bool absent> Observed compareErrno(forge_rt_execution *execution) {
        auto fault = faultSentinel;
        int32_t result = 73;
        const auto cell =
            execution->instance->windows->rows[forge::runtime::WindowsProcessState::errnoRow].start;
        const auto status = forge_rt_msvcrt_stricmp(execution->instance, execution->thread, cell,
                                                    absent ? 0 : cell + 1, &result, &fault);
        return {status, {static_cast<uint32_t>(result)}, faultOf(fault)};
    }

    template <bool absent>
    std::string comparisonEffects(const ServiceState &before, const ServiceState &after,
                                  const Observed &observed, forge_rt_execution *execution) {
        constexpr uint32_t result = absent ? INT32_MAX : '~' - '^';
        if (observed != Observed{FORGE_RT_OK, {result}}) {
            return mismatch("comparison", result, observed.values[0]);
        }

        auto expected = before;
        if (absent) {
            uint64_t cell = 0;
            REQUIRE(forge_rt_msvcrt_errno(execution->instance, execution->thread, &cell) ==
                    FORGE_RT_OK);
            expected.crtErrno = 22;
            put(expected, cell, 22, 4);
        }

        return differs(expected, after);
    }

    void sweepServices() {
        const Failure exhausted{{FORGE_RT_RESOURCE_EXHAUSTED}};
        const ServiceCase services[]{
            // The first write to a stream publishes its buffer as CRT stream storage.
            {"CRT stream buffer",
             nullptr,
             writeStdout,
             stdoutBuffered,
             {{{FORGE_RT_RESOURCE_EXHAUSTED, {73}}}}},
            // Preparing the outputs is an internal failure. The argument vector is a heap
            // block, and its failure is the Windows result -1 with ENOMEM and no output.
            {"__getmainargs",
             nullptr,
             mainArguments,
             argumentsPublished,
             {{{FORGE_RT_RESOURCE_EXHAUSTED, {71}}}, {{FORGE_RT_OK, {UINT32_MAX}}, heapExhausted}}},
            {"checked copy",
             nullptr,
             copyGuest,
             copied,
             {{{FORGE_RT_RESOURCE_EXHAUSTED, {outputSentinel}}}}},
            {"GetStartupInfoA",
             nullptr,
             startupInformation<true>,
             startupPublished<true>,
             {exhausted}},
            {"GetStartupInfoW",
             nullptr,
             startupInformation<false>,
             startupPublished<false>,
             {exhausted}},
            {"InitializeCriticalSection",
             nullptr,
             initializeSection,
             sectionInitialized,
             {exhausted}},
            {"DeleteCriticalSection", initializedSection, deleteSection, sectionDeleted, {}, true},
            {"checked read", nullptr, readImage, readTemplate, {}, true},
            {"_stricmp", nullptr, compareErrno<false>, comparisonEffects<false>, {}, true},
            {"_stricmp null", nullptr, compareErrno<true>, comparisonEffects<true>, {}, true},
        };

        for (const auto &service : services) {
            sweepServiceCase(service);
        }
    }

    enum class HostStep : uint8_t { Register, Enter, Leave, Detach };

    // A function-level host instance: registration of a host image, entry with a host stack,
    // and the operations that only remove records. One fresh instance per call, prepared up to
    // the step, which runs with this ordinal failing. Returns the allocations counted.
    uint64_t hostOnce(HostStep step, uint64_t ordinal, uint64_t points,
                      std::vector<uint64_t> &native) {
        constexpr uint64_t base = 0x1000, stackBase = 0x5000;
        std::array<uint8_t, 16> bytes{};
        std::array<uint8_t, 64> stackBytes{}, marks{};
        uint64_t claim = 0;
        const forge_rt_image_region rows[]{{base, 8, bytes.data(), rw, &claim},
                                           {base + 8, 8, bytes.data() + 8, r, &claim}};
        const forge_rt_image image{base, 0x100, rows, std::size(rows)};
        const forge_rt_stack stack{stackBase, stackBytes.size(), stackBytes.data(), marks.data(),
                                   stackBase + stackBytes.size() - 8};
        forge_rt_instance *instance = nullptr;
        forge_rt_thread_token thread = 0;
        forge_rt_invocation_token invocation = 91;
        REQUIRE(forge_rt_create(FORGE_RT_ABI_VERSION, &instance) == FORGE_RT_OK);
        REQUIRE(forge_rt_thread_create(instance, &thread) == FORGE_RT_OK);
        const auto &space = instance->addressSpace;

        if (step != HostStep::Register) {
            REQUIRE(forge_rt_register_image(instance, &image) == FORGE_RT_OK);
        }

        if (step == HostStep::Leave || step == HostStep::Detach) {
            REQUIRE(forge_rt_enter(instance, thread, &image, &stack, &invocation) == FORGE_RT_OK);
        }

        if (step == HostStep::Detach) {
            REQUIRE(forge_rt_leave(instance, thread, invocation) == FORGE_RT_OK);
        }

        const auto records = observeRecords(space);
        const auto held = claim;
        const auto call = [&] {
            switch (step) {
            case HostStep::Register:
                return Observed{forge_rt_register_image(instance, &image), {}};
            case HostStep::Enter:
                return Observed{forge_rt_enter(instance, thread, &image, &stack, &invocation), {}};
            case HostStep::Leave:
                return Observed{forge_rt_leave(instance, thread, invocation), {}};
            case HostStep::Detach:
                return Observed{forge_rt_detach_image(instance, &image), {}};
            }

            return Observed{};
        };
        const auto attempt = counted(ordinal, call);
        const bool reached = ordinal != 0 && ordinal <= points;
        REQUIRE(attempt.consumed == reached);

        if (ordinal == 0) {
            native = nativeAcquisitions(space, {}, attempt.records);
            REQUIRE(attempt.observed.status == FORGE_RT_OK);
        } else if (reached) {
            // Nothing is claimed, published or issued, and the retry succeeds.
            forge_rt_invocation_token current = 92;
            REQUIRE(attempt.observed.status == FORGE_RT_RESOURCE_EXHAUSTED);
            REQUIRE(observeRecords(space) == records && claim == held && invocation == 91);
            REQUIRE(forge_rt_current_invocation(instance, thread, &current) ==
                        FORGE_RT_INVALID_INVOCATION &&
                    current == 92);
            REQUIRE(releasedBefore(attempt, native, ordinal));
            REQUIRE(call().status == FORGE_RT_OK);
        } else {
            REQUIRE(attempt.observed.status == FORGE_RT_OK);
        }

        if (step == HostStep::Enter) {
            REQUIRE(forge_rt_leave(instance, thread, invocation) == FORGE_RT_OK);
        }

        if (step != HostStep::Detach) {
            REQUIRE(forge_rt_detach_image(instance, &image) == FORGE_RT_OK);
        }

        // A successful writable claim stays consumed for the lifetime of the storage.
        REQUIRE(claim != 0);
        REQUIRE(forge_rt_destroy(instance) == FORGE_RT_OK);
        stopRecording();
        return attempt.attempts;
    }

    void sweepHost() {
        constexpr const char *names[]{"host registration", "host entry", "host leave",
                                      "host detach"};

        for (const auto step :
             {HostStep::Register, HostStep::Enter, HostStep::Leave, HostStep::Detach}) {
            std::vector<uint64_t> native;
            const auto points = hostOnce(step, 0, 0, native);
            // Leave and detach only remove records, so they allocate nothing.
            REQUIRE((points == 0) == (step == HostStep::Leave || step == HostStep::Detach));

            for (uint64_t ordinal = 1; ordinal <= points + 1; ++ordinal) {
                const auto baseline = liveAllocations();
                REQUIRE(hostOnce(step, ordinal, points, native) ==
                        (ordinal <= points ? ordinal : points));
                REQUIRE(liveAllocations() == baseline);
            }

            report(names[static_cast<size_t>(step)], points, native);
        }
    }

    // Managed entry publishes the stack into capacity that registration reserved, and process
    // destruction retires the occurrence. Neither allocates.
    void enterAndReturn(forge_rt_execution *execution) { returnToHost(execution); }

    // Registration captures stdin, stdout and stderr in order, each by duplicating it. With
    // descriptors for only some captures, the capture at that position fails while the earlier
    // duplicates are held. The failure releases them and every block, publishes nothing at the
    // handle, and the retry captures all three, runs and retires them. Descriptors for all
    // three captures suffice for the whole registration.
    void sweepDescriptorCapture() {
        const Fixture fixture(enterAndReturn);

        // Every position must duplicate an open handle. A closed one is captured as absent.
        for (int standard = 0; standard < 3; ++standard) {
            if (fcntl(standard, F_GETFD) == -1) {
                REQUIRE(open("/dev/null", O_RDWR) == standard);
            }
        }

        for (size_t budget = 0; budget <= 3; ++budget) {
            const auto descriptors = openDescriptors();
            const auto baseline = liveAllocations();
            forge_rt_process *process = nullptr;
            REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
            const auto created = liveAllocations();
            const auto status = registerQuietly(process, fixture, budget);

            if (budget < 3) {
                REQUIRE(status == FORGE_RT_RESOURCE_EXHAUSTED);
                REQUIRE(liveAllocations() == created);
                REQUIRE(openDescriptors() == descriptors);
                REQUIRE(stateOf(process) == FORGE_RT_PROCESS_CREATED && refusesToRun(process));
                REQUIRE(registerQuietly(process, fixture) == FORGE_RT_OK);
            } else {
                REQUIRE(status == FORGE_RT_OK);
            }

            forge_rt_process_result result{};
            REQUIRE(openDescriptors().size() == descriptors.size() + 3);
            REQUIRE(forge_rt_process_run(process, nullptr, &result) == FORGE_RT_OK &&
                    result.value == 42);
            REQUIRE(openDescriptors() == descriptors);
            REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
            REQUIRE(liveAllocations() == baseline);
        }

        std::printf("descriptor capture: failures at positions 0, 1 and 2 released and retried, "
                    "3 descriptors suffice\n");
    }

    void sweepEntryAndRetirement() {
        const Fixture fixture(enterAndReturn);
        const auto baseline = liveAllocations();
        uint64_t entered = 0, retired = 0;
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        REQUIRE(registerQuietly(process, fixture) == FORGE_RT_OK);

        {
            forge_rt_process_result result{};
            const auto entry = counted(
                0, [&] { return Observed{forge_rt_process_run(process, nullptr, &result), {}}; });
            REQUIRE(entry.observed.status == FORGE_RT_OK && result.value == 42);
            entered = entry.attempts;
            const auto retirement =
                counted(0, [&] { return Observed{forge_rt_process_destroy(process), {}}; });
            REQUIRE(retirement.observed.status == FORGE_RT_OK);
            retired = retirement.attempts;
        }

        stopRecording();
        REQUIRE(liveAllocations() == baseline);
        report("managed entry", entered, {});
        report("retirement", retired, {});
        REQUIRE(entered == 0 && retired == 0);
    }

    // Repeated occurrences of one artifact start from the same records, with fresh
    // identities, no realization or protection change carried over, and a fresh stack.
    void realizeAndProtect(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        const uint8_t bytes[]{1, 2, 3, 4};
        forge_rt_memory_fault fault{};
        uint64_t block = 0;
        int32_t changed = 0;
        REQUIRE(forge_rt_write_guest(instance, thread, invocationOf(execution), imageBase + page,
                                     sizeof(bytes), bytes, sizeof(bytes), &fault) == FORGE_RT_OK);
        REQUIRE(forge_rt_msvcrt_malloc(instance, thread, 64, &block) == FORGE_RT_OK && block);
        REQUIRE(forge_rt_virtual_protect(instance, thread, imageBase + 2 * page, page, 2, block,
                                         &changed, &fault) == FORGE_RT_OK &&
                changed == 1);
        std::fill_n(execution->stackBytes, 64, 0xcc);
        std::fill_n(execution->stackMarks, 64, FORGE_RT_MARK_CONCRETE);
        REQUIRE(!observeRecords(instance->addressSpace).realized.empty());
        returnToHost(execution);
    }

    void freshThenChanged(forge_rt_execution *execution) {
        requireFreshOccurrence(execution);
        realizeAndProtect(execution);
    }

    void checkRepeatedOccurrences() {
        for (unsigned occurrence = 0; occurrence < 3; ++occurrence) {
            runOccurrence(freshThenChanged);
        }

        std::printf("repeated occurrences: 3 started fresh\n");
    }

    constexpr uint64_t reservationBase = 0x7ff000000000, reservationSize = 0x10000;

    // A reservation at the same guest base in every occurrence, and one automatic reservation
    // that the entry releases before it returns.
    void reserveAndRelease(forge_rt_execution *execution) {
        const auto status = forge::runtime::withInstance(execution->instance, [](auto &instance) {
            auto &space = instance.addressSpace;
            uint64_t placed = 0, released = 0;
            REQUIRE(space.reserve({reservationBase, reservationSize}, placed) == FORGE_RT_OK);
            REQUIRE(placed == reservationBase);
            REQUIRE(space.reserve({std::nullopt, page}, released) == FORGE_RT_OK);
            return space.releaseReservation(released);
        });

        REQUIRE(status == FORGE_RT_OK);
        returnToHost(execution);
    }

    // Managed retirement returns each reservation's host mapping exactly once. Occurrences own
    // disjoint mappings for the same guest range, and a refused return is reported by the close
    // that retires the occurrence, which still closes it.
    void checkReservationRetirement() {
        const Fixture fixture(reserveAndRelease);
        const auto baseline = liveNativeMappings();
        std::array<forge_rt_process *, 2> processes{};
        std::array<const void *, 2> starts{};
        resetNativeCount();

        for (size_t i = 0; i < processes.size(); ++i) {
            REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &processes[i]) == FORGE_RT_OK);
            REQUIRE(registerQuietly(processes[i], fixture) == FORGE_RT_OK);
            forge_rt_process_result result{};
            REQUIRE(forge_rt_process_run(processes[i], nullptr, &result) == FORGE_RT_OK);
            REQUIRE(result.kind == FORGE_RT_RETURNED && result.value == 42);

            const auto mappings = nativeMappings();
            REQUIRE(mappings.size() >= 2 && !mappings[mappings.size() - 2].released);
            starts[i] = mappings[mappings.size() - 2].start;
        }

        // Each run acquired two mappings and returned the released one.
        REQUIRE(nativeAcquisitionCount() == 4 && nativeReleaseCount() == 2);
        REQUIRE(liveNativeMappings() == baseline + 2);
        const auto *first = static_cast<const uint8_t *>(starts[0]);
        const auto *second = static_cast<const uint8_t *>(starts[1]);
        REQUIRE(first + reservationSize <= second || second + reservationSize <= first);

        // The first close is refused at its only mapping, and still closes the occurrence.
        failNativeRelease(1);
        REQUIRE(forge_rt_process_close(processes[0]) == FORGE_RT_INTERNAL_ERROR);
        REQUIRE(stateOf(processes[0]) == FORGE_RT_PROCESS_CLOSED);
        REQUIRE(abandonedNativeMappings() == 1 && liveNativeMappings() == baseline + 1);
        REQUIRE(forge_rt_process_close(processes[0]) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_destroy(processes[0]) == FORGE_RT_OK);
        REQUIRE(nativeReleaseCount() == 3);

        // The other occurrence's reservation is unaffected, and its destroy returns it.
        REQUIRE(forge_rt_process_destroy(processes[1]) == FORGE_RT_OK);
        REQUIRE(nativeReleaseCount() == 4 && liveNativeMappings() == baseline);
        releaseAbandonedMappings();
        REQUIRE(abandonedNativeMappings() == 0);
        std::printf("reservation retirement: 4 mappings, 1 refused return reported by close\n");
    }

    // Three reservations that the occurrence still owns when its entry returns. Retirement
    // returns them in identity order, so release ordinals 1, 2 and 3 are the first, middle and
    // last mapping.
    void reserveThree(forge_rt_execution *execution) {
        const auto status = forge::runtime::withInstance(execution->instance, [](auto &instance) {
            for (uint64_t i = 0; i < 3; ++i) {
                uint64_t placed = 0;
                const auto base = reservationBase + i * reservationSize;
                const auto reserved =
                    instance.addressSpace.reserve({base, reservationSize}, placed);

                if (reserved != FORGE_RT_OK || placed != base) {
                    return FORGE_RT_INTERNAL_ERROR;
                }
            }

            return FORGE_RT_OK;
        });

        REQUIRE(status == FORGE_RT_OK);
        returnToHost(execution);
    }

    // Runs one occurrence of the fixture and returns the starts of the three mappings it holds.
    std::array<const void *, 3> runReservingOccurrence(forge_rt_process *&process,
                                                       const Fixture &fixture) {
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        REQUIRE(registerQuietly(process, fixture) == FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process, nullptr, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == FORGE_RT_RETURNED && result.value == 42);

        const auto mappings = nativeMappings();
        REQUIRE(mappings.size() >= 3);
        std::array<const void *, 3> starts{};

        for (size_t i = 0; i < starts.size(); ++i) {
            const auto &mapping = mappings[mappings.size() - 3 + i];
            REQUIRE(!mapping.released && !mapping.abandoned);
            starts[i] = mapping.start;
        }

        return starts;
    }

    const NativeMappingRecord &mappingAt(const std::vector<NativeMappingRecord> &mappings,
                                         const void *start) {
        const auto found =
            std::find_if(mappings.rbegin(), mappings.rend(),
                         [&](const auto &mapping) { return mapping.start == start; });
        REQUIRE(found != mappings.rend());
        return *found;
    }

    // A destroy that retires a managed occurrence and meets a refused mapping return, with no
    // earlier close. The refusal at the first, middle or last mapping is reported, every other
    // mapping is still returned, and the handle stays valid and closed. The repeated destroy
    // releases the handle without touching the abandoned range again. A bystander occurrence
    // keeps its mapping throughout.
    void checkReservationDestroyFailure() {
        const Fixture fixture(reserveThree);
        const auto baseline = liveNativeMappings();
        forge_rt_process *bystander = nullptr;
        const auto kept = runReservingOccurrence(bystander, fixture);

        for (uint64_t refused = 1; refused <= 3; ++refused) {
            const auto allocations = liveAllocations();
            const auto live = liveNativeMappings();
            forge_rt_process *process = nullptr;
            const auto starts = runReservingOccurrence(process, fixture);
            REQUIRE(liveNativeMappings() == live + 3);

            resetNativeCount();
            failNativeRelease(refused);
            REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_INTERNAL_ERROR);
            REQUIRE(!nativeReleaseFailurePending());

            // The handle is valid and closed, its payload retired: it cannot run again.
            REQUIRE(stateOf(process) == FORGE_RT_PROCESS_CLOSED);
            forge_rt_process_result result{};
            REQUIRE(forge_rt_process_run(process, nullptr, &result) == FORGE_RT_INVALID_STATE);

            // Retirement continued past the refusal and abandoned only the refused mapping.
            REQUIRE(nativeReleaseCount() == 3);
            REQUIRE(abandonedNativeMappings() == 1 && liveNativeMappings() == live);

            {
                const auto mappings = nativeMappings();

                for (size_t i = 0; i < starts.size(); ++i) {
                    const auto &mapping = mappingAt(mappings, starts[i]);
                    const bool abandoned = i + 1 == refused;
                    REQUIRE(mapping.abandoned == abandoned && mapping.released == !abandoned);
                }

                for (const auto *start : kept) {
                    const auto &mapping = mappingAt(mappings, start);
                    REQUIRE(!mapping.released && !mapping.abandoned);
                }
            }

            // The repeated destroy releases the handle and retries nothing. Only the abandoned
            // range outlives it, until the test returns it.
            REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
            REQUIRE(nativeReleaseCount() == 3 && abandonedNativeMappings() == 1);
            REQUIRE(liveNativeMappings() == live && liveAllocations() == allocations);
            releaseAbandonedMappings();
            REQUIRE(abandonedNativeMappings() == 0);
        }

        resetNativeCount();
        REQUIRE(forge_rt_process_destroy(bystander) == FORGE_RT_OK);
        REQUIRE(nativeReleaseCount() == 3 && liveNativeMappings() == baseline);
        std::printf("reservation destroy: refusals at mappings 1, 2 and 3 reported by destroy, "
                    "6 other mappings returned once, 3 handles released by a repeated destroy\n");
    }

    // What a refused reservation must leave unchanged in a standalone address space: its
    // authoritative records and native ownership, the canonical bytes of its backings and the
    // host mappings that hold them. Reserved bytes are never read.
    struct ReservationState {
        ModelRecords records;
        uint64_t mapped = 0;
        std::vector<std::pair<uint64_t, const void *>> backings; // Identity, canonical bytes.
        std::vector<std::pair<const void *, size_t>> mappings;   // Live start and extent.

        bool operator==(const ReservationState &) const = default;
    };

    ReservationState observeReservations(const AddressSpace &space) {
        ReservationState state{observeRecords(space), space.mappedExtent(), {}, {}};

        for (const auto &backing : space.backings()) {
            state.backings.emplace_back(backing.id.value, backing.bytes);
        }

        for (const auto &mapping : nativeMappings()) {
            if (!mapping.released && !mapping.abandoned) {
                state.mappings.emplace_back(mapping.start, mapping.extent);
            }
        }

        return state;
    }

    // Independent address spaces own different host bytes, so they compare with every native
    // address removed and the extents kept.
    ReservationState withoutNativeAddresses(ReservationState state) {
        for (auto &backing : state.backings) {
            backing.second = nullptr;
        }

        for (auto &mapping : state.mappings) {
            mapping.first = nullptr;
        }

        return state;
    }

    constexpr uint64_t placementSentinel = 0xfeedfacecafebeef;
    constexpr forge::runtime::ReservationRequest rollbackRequest{std::nullopt, 2 * page};

    // The configuration that the rollback sweep repeats: one existing automatic reservation.
    void establishReservation(AddressSpace &space) {
        uint64_t placed = 0;
        REQUIRE(space.reserve({std::nullopt, page}, placed) == FORGE_RT_OK);
    }

    // A bookkeeping allocation that throws reaches the embedder as withInstance reports it.
    forge_rt_status attemptReservation(AddressSpace &space,
                                       const forge::runtime::ReservationRequest &request,
                                       uint64_t &placed) {
        try {
            return space.reserve(request, placed);
        } catch (const std::bad_alloc &) {
            return FORGE_RT_RESOURCE_EXHAUSTED;
        }
    }

    // The uninjected reservation in an independent space, and its observable result.
    struct ReservationReference {
        uint64_t base = 0, allocation = 0, backing = 0;
        ReservationState state;
    };

    // A reservation that just succeeded in this space matches the reference, with its
    // identities and placement. Retirement then returns both mappings exactly once.
    void requireReference(AddressSpace &space, uint64_t placed,
                          const ReservationReference &reference, uint64_t baseline) {
        const auto *allocation = space.allocationAt(placed);
        REQUIRE(placed == reference.base && allocation);
        REQUIRE(allocation->id.value == reference.allocation);
        REQUIRE(space.backings().back().id.value == reference.backing);
        REQUIRE(withoutNativeAddresses(observeReservations(space)) == reference.state);

        resetNativeCount();
        REQUIRE(space.retire() == FORGE_RT_OK && nativeReleaseCount() == 2);
        REQUIRE(liveNativeMappings() == baseline);
    }

    // The refused operation repeated against the same space, with nothing armed.
    void requireRetry(AddressSpace &space, const ReservationReference &reference,
                      uint64_t baseline) {
        uint64_t placed = placementSentinel;
        resetNativeCount();
        REQUIRE(space.reserve(rollbackRequest, placed) == FORGE_RT_OK);
        REQUIRE(nativeAcquisitionCount() == 1);
        requireReference(space, placed, reference, baseline);
    }

    // Every bookkeeping allocation a reservation reaches, with one existing reservation, fails
    // in a fresh space. The failure publishes nothing, writes no output, acquires no mapping
    // and consumes no identity, so a retry in the same space reaches the reference exactly.
    // Native refusals roll back the same way; invalid, conflicting and identity-exhausted
    // requests change nothing and are not retried while their condition holds.
    void checkReservationRollback() {
        const auto baseline = liveNativeMappings();
        ReservationReference reference;
        uint64_t points = 0;

        {
            AddressSpace space;
            establishReservation(space);
            uint64_t placed = placementSentinel;
            resetNativeCount();
            resetAllocationCount();
            REQUIRE(space.reserve(rollbackRequest, placed) == FORGE_RT_OK);
            points = allocationCount();
            REQUIRE(nativeAcquisitionCount() == 1 && nativeReleaseCount() == 0);

            const auto *allocation = space.allocationAt(placed);
            REQUIRE(allocation);
            reference = {placed, allocation->id.value, space.backings().back().id.value,
                         withoutNativeAddresses(observeReservations(space))};
            REQUIRE(space.retire() == FORGE_RT_OK && liveNativeMappings() == baseline);
        }

        // The count is observed, not assumed: container growth decides which insertions
        // allocate.
        REQUIRE(points > 0);
        uint64_t retried = 0;

        for (uint64_t ordinal = 1; ordinal <= points + 1; ++ordinal) {
            AddressSpace space;
            establishReservation(space);
            const auto before = observeReservations(space);
            uint64_t placed = placementSentinel;
            resetNativeCount();
            failAllocation(ordinal);
            const auto status = attemptReservation(space, rollbackRequest, placed);
            const bool reached = !injectionPending();
            failAllocation(0);
            REQUIRE(reached == (ordinal <= points));

            if (!reached) {
                REQUIRE(status == FORGE_RT_OK && nativeAcquisitionCount() == 1);
                requireReference(space, placed, reference, baseline);
                continue;
            }

            REQUIRE(status == FORGE_RT_RESOURCE_EXHAUSTED);
            REQUIRE(placed == placementSentinel && nativeAcquisitionCount() == 0);
            REQUIRE(observeReservations(space) == before);
            requireRetry(space, reference, baseline);
            ++retried;
        }

        for (const int error : {ENOMEM, EAGAIN, EINVAL}) {
            AddressSpace space;
            establishReservation(space);
            const auto before = observeReservations(space);
            uint64_t placed = placementSentinel;
            resetNativeCount();
            failNativeAcquisition(1, error);
            const auto status = space.reserve(rollbackRequest, placed);
            REQUIRE(!nativeInjectionPending() && nativeAcquisitionCount() == 1);
            REQUIRE(status ==
                    (error == EINVAL ? FORGE_RT_INTERNAL_ERROR : FORGE_RT_RESOURCE_EXHAUSTED));
            REQUIRE(placed == placementSentinel && observeReservations(space) == before);
            requireRetry(space, reference, baseline);
        }

        AddressSpace space;
        establishReservation(space);
        const auto existing = space.allocations().front().base;
        const auto before = observeReservations(space);

        const auto requireRefused = [&](const forge::runtime::ReservationRequest &request,
                                        forge_rt_status expected) {
            uint64_t placed = placementSentinel;
            resetNativeCount();
            REQUIRE(space.reserve(request, placed) == expected);
            REQUIRE(placed == placementSentinel && nativeAcquisitionCount() == 0);
            REQUIRE(observeReservations(space) == before);
        };

        requireRefused({std::nullopt, 0}, FORGE_RT_INVALID_ARGUMENT);
        requireRefused({std::nullopt, page + 1}, FORGE_RT_INVALID_ARGUMENT);
        requireRefused({existing + page, page}, FORGE_RT_INVALID_ARGUMENT);
        requireRefused({existing, page}, FORGE_RT_MAPPING_CONFLICT);

        forge::runtime::AddressSpaceTestAccess::leaveIdentities(space, 0);
        requireRefused(rollbackRequest, FORGE_RT_RESOURCE_EXHAUSTED);
        forge::runtime::AddressSpaceTestAccess::leaveIdentities(space, 1);
        forge::runtime::AddressSpaceTestAccess::leaveBackingIdentities(space, 0);
        requireRefused(rollbackRequest, FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(space.retire() == FORGE_RT_OK && liveNativeMappings() == baseline);

        std::printf("reservation rollback: %" PRIu64 " bookkeeping ordinals refused and retried, "
                    "ordinal %" PRIu64 " unconsumed, 3 native refusals retried, 6 refusals "
                    "unchanged\n",
                    retried, points + 1);
    }
} // namespace

int main(int argc, char **argv) {
    if (argc == 3 && std::strcmp(argv[1], "--trace") == 0) {
        const auto replays = forge::test::replayFile(argv[2]);
        std::printf("%s: %u replays passed\n", argv[2], replays);
        return 0;
    }

    if (argc != 2) {
        std::fprintf(stderr, "usage: %s <trace directory> | --trace <file>\n", argv[0]);
        return 2;
    }

    // A discarded first occurrence initializes function-local statics, which allocate once.
    runOccurrence(enterAndReturn);
    sweepRegistration();
    sweepDescriptorCapture();
    sweepServices();
    sweepHost();
    sweepEntryAndRetirement();
    checkRepeatedOccurrences();
    checkReservationDestroyFailure();
    checkReservationRetirement();
    checkReservationRollback();
    forge::test::sweepModeledTransactions();
    forge::test::replayCorpus(argv[1]);
    forge::test::runProperties();
    return 0;
}
