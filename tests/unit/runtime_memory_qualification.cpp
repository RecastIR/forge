#include "runtime_memory_replay.h"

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
#include <set>
#include <unistd.h>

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

    // The result of one swept call: its status and the values it reports. It has a fixed size,
    // so recording it allocates nothing inside the counted window.
    struct Observed {
        forge_rt_status status = FORGE_RT_OK;
        std::array<uint64_t, 2> values{};

        bool operator==(const Observed &) const = default;
    };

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
    // zero-filled writable data section, an import table with a function and a CRT data slot,
    // and the services the sweeps call. Its process parameters exceed the small-string size.
    struct Fixture {
        std::array<uint8_t, 0x400> headers{};
        std::array<forge_rt_backing, 3> backings{};
        std::array<forge_rt_region_template, 3> rows{};
        std::array<forge_rt_section_protection, 2> sections{};
        forge_rt_function_import function{0x4000, {"kernel32.dll", "GetCommandLineA"}};
        forge_rt_data_import data{0x4008, FORGE_RT_CRT_ACMDLN};
        std::array<forge_rt_import, 10> imports{{{"msvcrt.dll", "__iob_func"},
                                                 {"msvcrt.dll", "memcpy"},
                                                 {"msvcrt.dll", "fwrite"},
                                                 {"msvcrt.dll", "__getmainargs"},
                                                 {"msvcrt.dll", "malloc"},
                                                 {"msvcrt.dll", "free"},
                                                 {"kernel32.dll", "GetStartupInfoA"},
                                                 {"kernel32.dll", "InitializeCriticalSection"},
                                                 {"kernel32.dll", "DeleteCriticalSection"},
                                                 {"kernel32.dll", "GetCommandLineA"}}};
        std::array<const char *, 1> arguments{"an-argument-longer-than-the-small-string-capacity"};
        std::array<const char *, 1> environment{"FORGE_QUALIFICATION=a-long-environment-value"};
        forge_rt_process_startup startup{"C:\\qualification\\fixture.exe", arguments.size(),
                                         arguments.data(), environment.size(), environment.data()};
        forge_rt_query_header_artifact header{};

        explicit Fixture(void (*entry)(forge_rt_execution *)) {
            headers.fill(0x4d);
            backings = {{{headers.size(), headers.data(), nullptr, 0},
                         {0x3000, nullptr, nullptr, 0},
                         {0x10, nullptr, nullptr, 0}}};
            rows = {{{imageBase, headers.size(), 0, 0, r},
                     {imageBase + page, 0x3000, 1, 0, rw},
                     {imageBase + 0x4000, 0x10, 2, 0, r}}};
            sections = {{{0x1000, 0x3000, rw}, {0x4000, 0x1000, r}}};
            const forge_rt_artifact descriptor{
                7,           imageBase,       0x5000,          0,
                0,           backings.data(), backings.size(), rows.data(),
                rows.size(), imports.data(),  imports.size(),  entry};
            header = {{{{{{descriptor, "fixture.exe"}, &data, 1}, &function, 1}, 3},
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
    forge_rt_status registerQuietly(forge_rt_process *process, const Fixture &fixture) {
        static std::FILE *const sink = std::tmpfile();
        REQUIRE(sink);
        const int captured = fileno(sink);
        const int out = dup(1), error = dup(2);
        REQUIRE(captured >= 0 && out >= 0 && error >= 0);
        REQUIRE(dup2(captured, 1) == 1 && dup2(captured, 2) == 2);

        const auto status =
            forge_rt_process_register_with_startup(process, fixture.artifact(), &fixture.startup);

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
        const std::vector<AllocationRecord> *records = nullptr;
        std::vector<uint64_t> native;
        std::optional<ModelRecords> reference;
    } registration;

    // CRT stream storage occupies a lane chosen from the process token, so equivalent
    // occurrences place it at different VAs. Its records are compared relative to its base.
    ModelRecords comparable(ModelRecords records) {
        for (auto &allocation : records.allocations) {
            if (allocation[3] != static_cast<uint64_t>(ModelKind::Streams)) {
                continue;
            }

            const auto base = allocation[1], size = allocation[2];
            const auto inside = [&](uint64_t address) { return address - base < size; };
            allocation[1] = 0;

            for (auto &run : records.runs) {
                if (inside(run.first)) {
                    run.first -= base;
                    run.last -= base;
                }
            }

            for (auto &view : records.views) {
                if (inside(view.start)) {
                    view.start -= base;
                }
            }
        }

        return records;
    }

    void requireSameRecords(const ModelRecords &observed, const ModelRecords &reference) {
        const auto actual = comparable(observed), expected = comparable(reference);

        if (actual != expected) {
            std::fprintf(stderr, "records differ\nexpected:\n%sactual:\n%s",
                         describe(expected).c_str(), describe(actual).c_str());
            std::abort();
        }
    }

    // A retried or repeated registration publishes the reference records, with identities
    // restarting at one, and enters on a fresh stack that holds only the return marker.
    void requireFreshOccurrence(forge_rt_execution *execution) {
        constexpr size_t returnOffset = FORGE_RT_ENTRY_RSP - FORGE_RT_STACK_BASE;
        uint64_t marker = 0;
        std::memcpy(&marker, execution->stackBytes + returnOffset, sizeof(marker));
        REQUIRE(registration.reference.has_value());
        requireSameRecords(observeRecords(execution->instance->addressSpace),
                           *registration.reference);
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
            registration.reference = observeRecords(space);
        }

        requireFreshOccurrence(execution);
        returnToHost(execution);
    }

    // One registration with this ordinal failing, then the retry and the run when retry is
    // set, or retirement of the failed occurrence alone. Returns the allocations counted.
    uint64_t registerOnce(const Fixture &fixture, uint64_t ordinal, uint64_t points, bool retry) {
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        const auto attempt =
            counted(ordinal, [&] { return Observed{registerQuietly(process, fixture), {}}; });
        const bool reached = ordinal != 0 && ordinal <= points;
        REQUIRE(attempt.consumed == reached);

        if (reached) {
            // A failed registration leaves the handle retryable and releases every native
            // acquisition before it returns.
            forge_rt_process_state state = 0;
            REQUIRE(attempt.observed.status == FORGE_RT_RESOURCE_EXHAUSTED);
            REQUIRE(forge_rt_process_get_state(process, &state) == FORGE_RT_OK &&
                    state == FORGE_RT_PROCESS_CREATED);
            REQUIRE(releasedBefore(attempt, registration.native, ordinal));
        } else {
            REQUIRE(attempt.observed.status == FORGE_RT_OK);
        }

        registration.records = ordinal == 0 ? &attempt.records : nullptr;

        if (retry) {
            if (reached) {
                REQUIRE(registerQuietly(process, fixture) == FORGE_RT_OK);
            }

            forge_rt_process_result result{};
            REQUIRE(forge_rt_process_run(process, nullptr, &result) == FORGE_RT_OK &&
                    result.value == 42);
        }

        registration.records = nullptr;
        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
        stopRecording();
        return attempt.attempts;
    }

    void sweepRegistration() {
        const Fixture fixture(inspectRegistration);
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
    // swept transaction; state reads Windows state that the address space does not hold.
    struct ServiceCase {
        const char *name;
        void (*prepare)(forge_rt_execution *);
        Observed (*call)(forge_rt_execution *);
        std::array<uint64_t, 3> (*state)(forge_rt_execution *);
        // The documented results of a reached failure.
        std::vector<Observed> failures;
        bool infallible = false;
    };

    struct ServiceSweep {
        const ServiceCase *service = nullptr;
        uint64_t ordinal = 0;
        uint64_t points = 0;
        Observed reference;
        std::vector<uint64_t> native;
    } active;

    void sweepService(forge_rt_execution *execution) {
        const auto &service = *active.service;
        const auto &space = execution->instance->addressSpace;

        if (service.prepare) {
            service.prepare(execution);
        }

        const auto records = observeRecords(space);
        const auto state = service.state(execution);
        const auto before = backingIdentities(space);
        const auto attempt = counted(active.ordinal, [&] { return service.call(execution); });

        if (active.ordinal == 0) {
            active.points = attempt.attempts;
            active.reference = attempt.observed;
            active.native = nativeAcquisitions(space, before, attempt.records);

            if (service.infallible != (active.points == 0)) {
                std::fprintf(stderr, "sweep %s: %" PRIu64 " allocation points, status %d\n",
                             service.name, active.points, attempt.observed.status);
            }

            REQUIRE(service.infallible == (active.points == 0));
            returnToHost(execution);
            return;
        }

        const bool reached = active.ordinal <= active.points;
        REQUIRE(attempt.consumed == reached);

        if (!reached) {
            REQUIRE(attempt.observed == active.reference);
            returnToHost(execution);
            return;
        }

        // A reached failure has a documented result, changes no record and no Windows state,
        // and releases its native acquisitions. The retry then matches the reference.
        REQUIRE(std::ranges::find(service.failures, attempt.observed) != service.failures.end());
        REQUIRE(observeRecords(space) == records && service.state(execution) == state);
        REQUIRE(releasedBefore(attempt, active.native, active.ordinal));
        REQUIRE(service.call(execution) == active.reference);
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

    std::array<uint64_t, 3> crtState(forge_rt_execution *execution) {
        const auto &windows = *execution->instance->windows;
        return {windows.heapUsage, execution->instance->heap.size(),
                windows.criticalSections.size()};
    }

    std::array<uint64_t, 3> streamState(forge_rt_execution *execution) {
        const auto &streams = *execution->instance->windows->streams;
        return {streams.buffers[1] != nullptr, streams.files[1].base,
                static_cast<uint32_t>(streams.files[1].count)};
    }

    Observed writeStdout(forge_rt_execution *execution) {
        uint64_t base = 0, elements = 73;
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_msvcrt_iob_func(execution->instance, execution->thread, &base) ==
                FORGE_RT_OK);
        const auto status =
            forge_rt_msvcrt_fwrite(execution->instance, execution->thread, imageBase + page, 1, 16,
                                   base + 48, &elements, &fault);
        return {status, {elements}};
    }

    Observed mainArguments(forge_rt_execution *execution) {
        int32_t result = 71;
        forge_rt_memory_fault fault{};
        execution->instance->windows->crtErrno = 0;
        const auto status = forge_rt_msvcrt_getmainargs(
            execution->instance, execution->thread, imageBase + page, imageBase + 2 * page,
            imageBase + 3 * page, 0, 0, &result, &fault);
        return {status,
                {static_cast<uint32_t>(result),
                 static_cast<uint32_t>(execution->instance->windows->crtErrno)}};
    }

    Observed startupInformation(forge_rt_execution *execution) {
        forge_rt_memory_fault fault{};
        return {forge_rt_get_startup_info_a(execution->instance, execution->thread,
                                            imageBase + 2 * page + 0x100, &fault),
                {}};
    }

    Observed initializeSection(forge_rt_execution *execution) {
        forge_rt_memory_fault fault{};
        return {forge_rt_initialize_critical_section(execution->instance, execution->thread,
                                                     imageBase + 3 * page + 0x40, &fault),
                {}};
    }

    void initializedSection(forge_rt_execution *execution) {
        REQUIRE(initializeSection(execution).status == FORGE_RT_OK);
    }

    Observed deleteSection(forge_rt_execution *execution) {
        forge_rt_memory_fault fault{};
        return {forge_rt_delete_critical_section(execution->instance, execution->thread,
                                                 imageBase + 3 * page + 0x40, &fault),
                {}};
    }

    // A guest-to-guest copy that crosses into a pristine page realizes the destination.
    Observed copyGuest(forge_rt_execution *execution) {
        uint64_t result = 0;
        forge_rt_memory_fault fault{};
        const auto status =
            forge_rt_msvcrt_memcpy(execution->instance, execution->thread, imageBase + 2 * page - 8,
                                   imageBase + 3 * page, 16, &result, &fault);
        return {status, {result}};
    }

    // A checked read through the managed invocation. Reads never realize.
    Observed readImage(forge_rt_execution *execution) {
        uint64_t value = 0;
        forge_rt_memory_fault fault{};
        const auto status =
            forge_rt_read_guest(execution->instance, execution->thread, invocationOf(execution),
                                imageBase + page, sizeof(value), &value, sizeof(value), &fault);
        return {status, {value}};
    }

    void sweepServices() {
        constexpr Observed exhausted{FORGE_RT_RESOURCE_EXHAUSTED, {}};
        const ServiceCase services[]{
            // The first write to a stream publishes its buffer as CRT stream storage.
            {"CRT stream buffer",
             nullptr,
             writeStdout,
             streamState,
             {{FORGE_RT_RESOURCE_EXHAUSTED, {73}}}},
            // Preparing the outputs is an internal failure. The argument vector is a heap
            // block, and its failure is the Windows result -1 with ENOMEM and no output.
            {"__getmainargs",
             nullptr,
             mainArguments,
             crtState,
             {{FORGE_RT_RESOURCE_EXHAUSTED, {71, 0}}, {FORGE_RT_OK, {UINT32_MAX, 12}}}},
            {"checked copy", nullptr, copyGuest, crtState, {{FORGE_RT_RESOURCE_EXHAUSTED, {0}}}},
            {"GetStartupInfoA", nullptr, startupInformation, crtState, {exhausted}},
            {"InitializeCriticalSection", nullptr, initializeSection, crtState, {exhausted}},
            {"DeleteCriticalSection", initializedSection, deleteSection, crtState, {}, true},
            {"checked read", nullptr, readImage, crtState, {}, true},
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
    sweepServices();
    sweepHost();
    sweepEntryAndRetirement();
    checkRepeatedOccurrences();
    forge::test::sweepModeledTransactions();
    forge::test::replayCorpus(argv[1]);
    forge::test::runProperties();
    return 0;
}
