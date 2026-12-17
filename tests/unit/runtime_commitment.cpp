#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/process_image.h"
#include "../support/address_space_test_access.h"
#include <forge/msvcrt_process.h>
#include <forge/process.h>
#include <forge/runtime.h>

#include <algorithm>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <mutex>
#include <span>
#include <string>
#include <sys/mman.h>
#include <vector>

namespace {
    using namespace forge::runtime;

    void require(bool passed, const char *expression, int line) {
        if (!passed) {
            std::fprintf(stderr, "runtime_commitment.cpp:%d: %s\n", line, expression);
            std::abort();
        }
    }

#define REQUIRE(...) require((__VA_ARGS__), #__VA_ARGS__, __LINE__)

    constexpr auto readWrite = FORGE_RT_READ | FORGE_RT_WRITE;
    constexpr uint64_t page = FORGE_RT_GUEST_PAGE_SIZE;
    constexpr int32_t enomem = 12;

    // The account's definition, read from the runs rather than from the account.
    uint64_t committedRunBytes(const AddressSpace &space) {
        uint64_t total = 0;

        for (const auto &run : space.pageRuns()) {
            if (run.state.commitment == Commitment::Committed) {
                total += run.last - run.first + 1;
            }
        }

        return total;
    }

    bool balanced(const AddressSpace &space) {
        return space.committed() == committedRunBytes(space);
    }

    ImagePublication external(const forge_rt_image &image) {
        return {image, AllocationKind::ExternalStorage, AllocationOwner::Host, ReleaseRule::Detach};
    }

    // Every record that a refused publication must leave as it was.
    struct Published {
        std::vector<uint64_t> allocations, backings;
        std::vector<std::array<uint64_t, 4>> runs;

        bool operator==(const Published &) const = default;
    };

    Published published(const AddressSpace &space) {
        Published records;

        for (const auto &allocation : space.allocations()) {
            records.allocations.push_back(allocation.id.value);
        }

        for (const auto &backing : space.backings()) {
            records.backings.push_back(backing.id.value);
        }

        for (const auto &run : space.pageRuns()) {
            records.runs.push_back({run.first, run.last, run.allocation.value,
                                    static_cast<uint64_t>(run.state.commitment)});
        }

        return records;
    }

    // One host row lending size bytes at base. The bytes are never read or written.
    struct HostRow {
        HostRow(uint64_t base, uint64_t size, uint32_t permissions = readWrite)
            : row{base, size, storage.data(), permissions, &claim}, image{base, size, &row, 1} {}

        HostRow(const HostRow &) = delete;
        HostRow &operator=(const HostRow &) = delete;

        std::array<uint8_t, 16> storage{};
        uint64_t claim = 0;
        forge_rt_image_region row;
        forge_rt_image image;
    };

    struct HostStack {
        explicit HostStack(uint64_t base)
            : stack{base, bytes.size(), bytes.data(), marks.data(), base + bytes.size() - 8} {}

        HostStack(const HostStack &) = delete;
        HostStack &operator=(const HostStack &) = delete;

        std::array<uint8_t, 64> bytes{}, marks{};
        forge_rt_stack stack;
    };

    // Lent bytes and the whole stack are charged. A range that lends nothing, removal of what
    // was charged and retirement keep the account equal to the committed runs.
    void testAccount() {
        HostRow first(0x1000, 16), second(0x9000, 16), third(0xa000, 16);
        const forge_rt_image range{0x3000, 0x100, nullptr, 0};
        HostStack storage(0x5000);
        Thread thread;
        const StackPublication activation{storage.stack, thread, AllocationOwner::Host};
        AddressSpace space;
        REQUIRE(space.committed() == 0 && space.commitLimit() == UINT64_MAX);

        REQUIRE(space.publish(external(range)) == FORGE_RT_OK);
        REQUIRE(space.committed() == 0 && balanced(space));
        REQUIRE(space.publish(external(first.image), activation) == FORGE_RT_OK);
        REQUIRE(space.committed() == 16 + storage.bytes.size() && balanced(space));

        // A repeated registration publishes nothing and charges nothing.
        REQUIRE(space.publish(external(first.image)) == FORGE_RT_OK);
        REQUIRE(space.committed() == 16 + storage.bytes.size());

        // A charge that would pass the ceiling by one byte is refused before preparation: no
        // claim, record, run or identity is consumed. The exact fit is admitted.
        const auto charged = space.committed();
        AddressSpaceTestAccess::limitCommitment(space, charged + 15);
        const auto before = published(space);
        REQUIRE(space.publish(external(second.image)) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(second.claim == 0 && published(space) == before && space.committed() == charged);
        AddressSpaceTestAccess::limitCommitment(space, charged + 16);
        REQUIRE(space.publish(external(second.image)) == FORGE_RT_OK && second.claim != 0);
        // The range, the image and the stack hold identities 1 to 3.
        REQUIRE(space.find(second.image)->id.value == 4);
        REQUIRE(space.committed() == space.commitLimit() && balanced(space));
        REQUIRE(space.admitsCommitment(0) && !space.admitsCommitment(1));

        // Removal returns exactly the removed charge. A ceiling below the account admits
        // nothing further, not even a range without commitment.
        REQUIRE(space.release(first.image, ReleaseRule::Detach));
        REQUIRE(space.committed() == storage.bytes.size() + 16 && balanced(space));
        AddressSpaceTestAccess::limitCommitment(space, space.committed() - 1);
        REQUIRE(!space.admitsCommitment(0));
        REQUIRE(space.publish(external(third.image)) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(third.claim == 0);
        thread.stack = storage.stack;
        REQUIRE(space.releaseStack(thread) && space.committed() == 16 && balanced(space));

        REQUIRE(space.retire() == FORGE_RT_OK);
        REQUIRE(space.committed() == 0 && space.allocations().empty());
    }

    // Disjoint allocations reach 2^64 committed bytes only when every VA, including zero, is
    // committed. The account refuses that charge although the ceiling is unenforced.
    void testRepresentableAccount() {
        constexpr uint64_t half = uint64_t{1} << 63U;
        HostRow low(0, half, FORGE_RT_READ), high(half, half, FORGE_RT_READ);
        HostRow shorter(half, half - 1, FORGE_RT_READ);
        AddressSpace space;
        REQUIRE(space.publish(external(low.image)) == FORGE_RT_OK && space.committed() == half);

        const auto before = published(space);
        REQUIRE(space.publish(external(high.image)) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(high.claim == 0 && published(space) == before && space.committed() == half);
        REQUIRE(space.publish(external(shorter.image)) == FORGE_RT_OK);
        REQUIRE(space.committed() == UINT64_MAX && balanced(space));
        REQUIRE(space.release(low.image, ReleaseRule::Detach) && space.committed() == half - 1);
        REQUIRE(space.retire() == FORGE_RT_OK);
        REQUIRE(space.committed() == 0);
    }

    constexpr uint64_t smallBase = 0x400000;
    constexpr uint8_t literal[4]{'t', 'e', 's', 't'};
    constexpr forge_rt_backing smallBackings[]{{8, nullptr, nullptr, 0}, {4, literal, nullptr, 0}};
    constexpr forge_rt_region_template smallRows[]{{smallBase, 8, 0, 0, readWrite},
                                                   {smallBase + 0x40, 4, 1, 0, FORGE_RT_READ}};

    void returnToHost(forge_rt_execution *execution) {
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
    }

    // The primary stack slot refuses a stack the ceiling cannot admit, so managed entry never
    // fails. The account returns to zero when the occurrence retires.
    void testStackSlot() {
        const forge_rt_artifact artifact{FORGE_RT_ARTIFACT_VERSION,
                                         smallBase,
                                         0x100,
                                         8,
                                         8,
                                         smallBackings,
                                         std::size(smallBackings),
                                         smallRows,
                                         std::size(smallRows),
                                         nullptr,
                                         0,
                                         returnToHost};
        ProcessImage image(artifact);
        auto &space = image.instance.addressSpace;
        REQUIRE(space.commitLimit() == processCommitLimit && space.committed() == 0);
        REQUIRE(image.prepare() == FORGE_RT_OK);
        REQUIRE(space.committed() == 12 && balanced(space));

        AddressSpaceTestAccess::limitCommitment(space, space.committed() + FORGE_RT_STACK_SIZE - 1);
        REQUIRE(image.reservePrimaryStackSlot() == FORGE_RT_RESOURCE_EXHAUSTED);
        AddressSpaceTestAccess::limitCommitment(space, space.committed() + FORGE_RT_STACK_SIZE);
        REQUIRE(image.reservePrimaryStackSlot() == FORGE_RT_OK);

        REQUIRE(image.retire() == FORGE_RT_OK);
        REQUIRE(space.committed() == 0 && space.allocations().empty());
    }

    struct Registration {
        forge_rt_status registered = FORGE_RT_INTERNAL_ERROR;
        forge_rt_process_result result{};
    };

    // Register and, when that succeeds, run one artifact in a fresh process.
    Registration registerAndRun(const forge_rt_artifact &artifact,
                                const forge_rt_process_startup *startup = nullptr) {
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        Registration outcome;
        outcome.registered =
            startup ? forge_rt_process_register_with_startup(process, &artifact, startup)
                    : forge_rt_process_register(process, &artifact);
        forge_rt_process_state state = 0;
        REQUIRE(forge_rt_process_get_state(process, &state) == FORGE_RT_OK);

        if (outcome.registered == FORGE_RT_OK) {
            REQUIRE(state == FORGE_RT_PROCESS_READY);
            REQUIRE(forge_rt_process_run(process, nullptr, &outcome.result) == FORGE_RT_OK);
        } else {
            // A refused registration leaves the process registrable.
            REQUIRE(state == FORGE_RT_PROCESS_CREATED);
        }

        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
        return outcome;
    }

    bool returned(const Registration &outcome) {
        return outcome.registered == FORGE_RT_OK && outcome.result.kind == FORGE_RT_RETURNED &&
               outcome.result.value == 42;
    }

    // The committed bytes of the Windows state, measured at entry: everything except the
    // image's lent bytes and the stack.
    uint64_t windowsCharge = 0;
    uint64_t lentCharge = 0;

    void measureWindowsCharge(forge_rt_execution *execution) {
        auto &instance = *execution->instance;

        {
            const std::lock_guard lock(instance.mutex);
            const auto &space = instance.addressSpace;
            REQUIRE(space.commitLimit() == processCommitLimit && balanced(space));
            windowsCharge = space.committed() - lentCharge - FORGE_RT_STACK_SIZE;
        }

        returnToHost(execution);
    }

    // The account reaches the ceiling exactly. The heap then refuses even one byte, as NULL
    // with ENOMEM, and the refusal leaves no block, placement or CRT charge.
    void exhaustAtCeiling(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        auto &windows = *instance->windows;
        const auto hint = instance->nextHeapAddress;
        const auto usage = windows.heapUsage;

        {
            const std::lock_guard lock(instance->mutex);
            REQUIRE(instance->addressSpace.committed() == processCommitLimit);
            REQUIRE(balanced(instance->addressSpace));
        }

        uint64_t address = 91;
        windows.crtErrno = 0;
        REQUIRE(forge_rt_msvcrt_malloc(instance, execution->thread, 1, &address) == FORGE_RT_OK);
        REQUIRE(address == 0 && windows.crtErrno == enomem && instance->heap.empty());
        REQUIRE(instance->nextHeapAddress == hint && windows.heapUsage == usage);
        returnToHost(execution);
    }

    // Host address space reserved without access, so that rows can lend more bytes than the
    // host could commit. Registration of a v1 to v5 image reads the DOS header at the image
    // base to classify its subsystem, so the first page is readable zeros. No other lent byte
    // is read before entry.
    class Reservation {
      public:
        explicit Reservation(uint64_t size)
            : length(size), bytes(mmap(nullptr, size, PROT_NONE, MAP_PRIVATE | MAP_ANON, -1, 0)) {
            REQUIRE(bytes != MAP_FAILED && mprotect(bytes, page, PROT_READ) == 0);
        }

        Reservation(const Reservation &) = delete;
        Reservation &operator=(const Reservation &) = delete;

        ~Reservation() { REQUIRE(munmap(bytes, length) == 0); }

        const void *data() const { return bytes; }

      private:
        uint64_t length;
        void *bytes;
    };

    constexpr uint64_t largeBase = uint64_t{1} << 32U;

    forge_rt_artifact immutableImage(uint64_t size, const forge_rt_backing &backing,
                                     const forge_rt_region_template *rows, uint64_t rowCount,
                                     void (*entry)(forge_rt_execution *)) {
        return {FORGE_RT_ARTIFACT_VERSION,
                largeBase,
                size,
                0,
                0,
                &backing,
                1,
                rows,
                rowCount,
                nullptr,
                0,
                entry};
    }

    // An image that lends L bytes is admitted exactly when L, the Windows state and the stack
    // fit the ceiling. One byte more is refused at the stack slot, during registration.
    void testRegistrationCeiling() {
        // Measure the Windows charge with a one-page image of the same descriptor version.
        std::array<uint8_t, page> small{};
        const forge_rt_backing smallBacking{page, small.data(), nullptr, 0};
        const forge_rt_region_template smallRow{largeBase, page, 0, 0, FORGE_RT_READ};
        lentCharge = page;
        REQUIRE(returned(registerAndRun(
            immutableImage(page, smallBacking, &smallRow, 1, measureWindowsCharge))));
        // Without a consuming import, the Windows state lends the TIB stack bounds, the TIB self
        // pointer and the errno cell.
        REQUIRE(windowsCharge == 16 + 8 + 4);

        const auto admitted = processCommitLimit - windowsCharge - FORGE_RT_STACK_SIZE;
        const Reservation reservation(processCommitLimit + page);
        const forge_rt_backing large{processCommitLimit + page, reservation.data(), nullptr, 0};
        const forge_rt_region_template over{largeBase, admitted + 1, 0, 0, FORGE_RT_READ};
        const forge_rt_region_template fit{largeBase, admitted, 0, 0, FORGE_RT_READ};
        REQUIRE(registerAndRun(immutableImage(admitted + 1, large, &over, 1, exhaustAtCeiling))
                    .registered == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(
            returned(registerAndRun(immutableImage(admitted, large, &fit, 1, exhaustAtCeiling))));

        // Two v1 rows alias one immutable template. Each is charged, and their sum is refused
        // at image publication although the template alone would fit.
        const auto alias = processCommitLimit / 2 + 1;
        const forge_rt_backing aliased{alias, reservation.data(), nullptr, 0};
        const forge_rt_region_template rows[]{{largeBase, alias, 0, 0, FORGE_RT_READ},
                                              {largeBase + alias, alias, 0, 0, FORGE_RT_READ}};
        REQUIRE(
            registerAndRun(immutableImage(2 * alias, aliased, rows, 2, returnToHost)).registered ==
            FORGE_RT_RESOURCE_EXHAUSTED);

        // A v6 image without sections leaves every lent byte committed. Lending past the
        // ceiling is refused, which is the documented limitation of the finite ceiling.
        const forge_rt_region_template beyond{largeBase, processCommitLimit + 1, 0, 0,
                                              FORGE_RT_READ};
        const forge_rt_artifact descriptor{FORGE_RT_PROTECTION_ARTIFACT_VERSION,
                                           largeBase,
                                           processCommitLimit + page,
                                           0,
                                           0,
                                           &large,
                                           1,
                                           &beyond,
                                           1,
                                           nullptr,
                                           0,
                                           returnToHost};
        const forge_rt_protection_artifact sectionless{
            {{{{descriptor, "sectionless.exe"}, nullptr, 0}, nullptr, 0}, 3}, nullptr, 0};
        REQUIRE(registerAndRun(sectionless.pe.functions.crt.named.artifact).registered ==
                FORGE_RT_RESOURCE_EXHAUSTED);
    }

    // Two sections of the largest disjoint extents that 32-bit section fields describe: the
    // committed image the contract bounds below 2^33 bytes.
    constexpr uint64_t sectionImageBase = 0x140000000;
    constexpr uint32_t firstSectionSize = 0xfffff000 - 0x1000, secondSectionRva = 0xfffff000;
    constexpr uint32_t secondSectionSize = 0xfffff000;
    constexpr uint64_t sectionImageSize = uint64_t{secondSectionRva} + secondSectionSize;

    // A full CRT heap fits beside the largest section image. Every NULL comes from the CRT
    // budget, never from the ceiling. Realization and protection changes charge nothing.
    void fillHeapBesideSections(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        auto &windows = *instance->windows;
        const auto &space = instance->addressSpace;
        const auto initial = space.committed();
        REQUIRE(balanced(space) && initial >= firstSectionSize + uint64_t{secondSectionSize});
        REQUIRE(initial < processCommitLimit);

        forge_rt_invocation_token invocation{};
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_current_invocation(instance, thread, &invocation) == FORGE_RT_OK);
        const uint32_t value = 73;
        const auto written = sectionImageBase + 0x2000;
        REQUIRE(forge_rt_write_guest(instance, thread, invocation, written, 4, &value, 4, &fault) ==
                FORGE_RT_OK);
        int32_t changed = 0;
        REQUIRE(forge_rt_virtual_protect(instance, thread, written, 1, 2, FORGE_RT_STACK_BASE + 128,
                                         &changed, &fault) == FORGE_RT_OK &&
                changed == 1);
        REQUIRE(space.committed() == initial && balanced(space));
        REQUIRE(!space.realizedRanges().empty() || !space.omittedRealizations().empty());

        std::vector<uint64_t> blocks;
        uint64_t charged = 0;

        for (uint64_t size = uint64_t{1} << 20U; size != 0;) {
            uint64_t address = 91;
            windows.crtErrno = 0;
            REQUIRE(forge_rt_msvcrt_malloc(instance, thread, size, &address) == FORGE_RT_OK);

            if (address) {
                blocks.push_back(address);
                charged += size;
                continue;
            }

            REQUIRE(windows.crtErrno == enomem && space.admitsCommitment(size));
            size /= 2;
        }

        REQUIRE(windows.heapUsage + 257 > size_t{64} * 1024 * 1024);
        REQUIRE(space.committed() == initial + charged && balanced(space));

        for (const auto address : blocks) {
            REQUIRE(forge_rt_msvcrt_free(instance, thread, address) == FORGE_RT_OK);
        }

        REQUIRE(space.committed() == initial && balanced(space));
        returnToHost(execution);
    }

    void testMaximalSections() {
        std::array<uint8_t, page> initial{};
        const forge_rt_fragment fragment{0, initial.size(), initial.data()};
        const forge_rt_backing backing{initial.size(), nullptr, &fragment, 1};
        const forge_rt_region_template row{sectionImageBase + 0x2000, page, 0, 0, readWrite};
        // Version 8 requires a loader-written section, so the second one is.
        constexpr auto loader = readWrite | FORGE_RT_LOADER_MAY_WRITE;
        const forge_rt_section_protection sections[]{{0x1000, firstSectionSize, readWrite},
                                                     {secondSectionRva, secondSectionSize, loader}};
        const forge_rt_loader_pages loaderPages[]{{secondSectionRva, secondSectionRva}};
        const forge_rt_artifact descriptor{FORGE_RT_LOADER_PAGES_ARTIFACT_VERSION,
                                           sectionImageBase,
                                           sectionImageSize,
                                           0,
                                           0,
                                           &backing,
                                           1,
                                           &row,
                                           1,
                                           nullptr,
                                           0,
                                           fillHeapBesideSections};
        const forge_rt_loader_pages_artifact artifact{
            {{{{{{descriptor, "sections.exe"}, nullptr, 0}, nullptr, 0}, 3},
              sections,
              std::size(sections)},
             0},
            loaderPages,
            std::size(loaderPages)};
        REQUIRE(
            returned(registerAndRun(artifact.header.protection.pe.functions.crt.named.artifact)));
    }

    // The process-parameters allocation at entry: the bytes its runs commit, and its extent.
    uint64_t parameterCommitted = 0, parameterExtent = 0;

    void measureParameterCharge(forge_rt_execution *execution) {
        auto &instance = *execution->instance;

        {
            const std::lock_guard lock(instance.mutex);
            const auto &space = instance.addressSpace;
            REQUIRE(balanced(space));
            const auto allocation = std::ranges::find(
                space.allocations(), AllocationKind::ProcessParameters, &Allocation::kind);
            REQUIRE(allocation != space.allocations().end());
            parameterExtent = allocation->size;
            parameterCommitted = 0;

            for (const auto &run : space.pageRuns()) {
                if (run.allocation.value == allocation->id.value &&
                    run.state.commitment == Commitment::Committed) {
                    parameterCommitted += run.last - run.first + 1;
                }
            }
        }

        returnToHost(execution);
    }

    // The bytes the parameter rows lend, derived from the inputs alone, for an artifact that
    // reads the command line through GetCommandLineA, __getmainargs and _acmdln, the
    // environment through __initenv and the startup strings through GetStartupInfoA. No
    // argument holds a space, tab, quote or backslash, so the command line joins them with
    // single spaces. The reserved TEB hole and the alignment between rows lend nothing.
    uint64_t parameterBytes(const std::string &path, std::span<const std::string> arguments,
                            std::span<const std::string> environment) {
        uint64_t command = path.size(), variables = 0;

        for (const auto &argument : arguments) {
            command += 1 + argument.size();
        }

        for (const auto &variable : environment) {
            variables += variable.size() + 1;
        }

        constexpr uint64_t tib = 16 + 8, errnoCell = 4, crtCells = 24;
        // Both command lines are NUL-terminated, in one-byte and two-byte units.
        const auto commandLines = (command + 1) * 3;
        // The CRT block: its cells, _acmdln, then the aligned __initenv table and its strings.
        const auto table = (crtCells + command + 1 + 7) & ~uint64_t{7};
        const auto crtBlock = table + (environment.size() + 1) * 8 + variables;
        // Each startup string in both encodings: shell, desktop and the executable path.
        const auto startupText = [](uint64_t length) { return (length + 1) * 3; };
        const auto startup = startupText(0) + startupText(std::strlen("winsta0\\default")) +
                             startupText(path.size());

        return tib + errnoCell + commandLines + crtBlock + startup;
    }

    // Process parameters commit exactly the rows they lend, which stay below the allocation's
    // extent. The enforced input limits bound that charge: a 32,766-character executable path,
    // which is also the whole command line, and a 1 MiB environment of 131,072 entries reach
    // the bound exactly, and one character or entry more is refused.
    void testParameterCharge() {
        std::array<uint8_t, 0x200> headers{};
        const forge_rt_backing backings[]{{headers.size(), headers.data(), nullptr, 0},
                                          {24, nullptr, nullptr, 0}};
        const forge_rt_region_template rows[]{
            {sectionImageBase, headers.size(), 0, 0, FORGE_RT_READ},
            {sectionImageBase + page, 24, 1, 0, FORGE_RT_READ}};
        constexpr forge_rt_data_import slots[]{{0x1000, FORGE_RT_CRT_ACMDLN},
                                               {0x1008, FORGE_RT_CRT_INITENV},
                                               {0x1010, FORGE_RT_CRT_ARGV}};
        constexpr forge_rt_import imports[]{{"kernel32.dll", "GetCommandLineA"},
                                            {"msvcrt.dll", "__getmainargs"},
                                            {"kernel32.dll", "GetStartupInfoA"}};
        const forge_rt_artifact descriptor{FORGE_RT_CRT_ARTIFACT_VERSION,
                                           sectionImageBase,
                                           2 * page,
                                           0,
                                           0,
                                           backings,
                                           std::size(backings),
                                           rows,
                                           std::size(rows),
                                           imports,
                                           std::size(imports),
                                           measureParameterCharge};
        const auto charge = [&](const std::string &path, std::span<const std::string> arguments,
                                std::span<const std::string> environment, bool withArgv = false) {
            const forge_rt_crt_artifact artifact{{descriptor, "charge.exe"},
                                                 slots,
                                                 withArgv ? std::size(slots)
                                                          : std::size(slots) - 1};
            std::vector<const char *> argumentText, variableText;

            for (const auto &argument : arguments) {
                argumentText.push_back(argument.c_str());
            }

            for (const auto &variable : environment) {
                variableText.push_back(variable.c_str());
            }

            const forge_rt_process_startup startup{path.c_str(), argumentText.size(),
                                                   argumentText.data(), variableText.size(),
                                                   variableText.data()};
            parameterCommitted = parameterExtent = 0;
            const auto outcome = registerAndRun(artifact.named.artifact, &startup);

            if (outcome.registered != FORGE_RT_OK) {
                return outcome.registered;
            }

            REQUIRE(returned(outcome));
            const auto extraCell = withArgv ? sizeof(uint64_t) : 0;
            REQUIRE(parameterCommitted == parameterBytes(path, arguments, environment) + extraCell);
            REQUIRE(parameterCommitted < parameterExtent);
            return FORGE_RT_OK;
        };

        const std::string modestArguments[]{"first", "second-argument"};
        const std::string modestEnvironment[]{"A=1", "FORGE_CHARGE=modest"};
        REQUIRE(charge("C:\\charge\\modest.exe", modestArguments, modestEnvironment) ==
                FORGE_RT_OK);

        // 131,072 variables of seven characters and a NUL fill the 1 MiB environment.
        const auto longest = "C:\\" + std::string(32763, 'x');
        std::vector<std::string> fullEnvironment(131072, "CHARGE=");
        REQUIRE(parameterBytes(longest, {}, fullEnvironment) == 2326633);
        REQUIRE(charge(longest, {}, fullEnvironment) == FORGE_RT_OK);
        REQUIRE(parameterCommitted == 2326633);
        REQUIRE(charge(longest, {}, fullEnvironment, true) == FORGE_RT_OK);
        REQUIRE(parameterCommitted == 2326641);

        const std::string oneArgument[]{"a"};
        REQUIRE(charge(longest + "x", {}, fullEnvironment) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(charge(longest, oneArgument, fullEnvironment) == FORGE_RT_INVALID_ARGUMENT);
        fullEnvironment.front() = "CHARGES=";
        REQUIRE(charge(longest, {}, fullEnvironment) == FORGE_RT_INVALID_ARGUMENT);
        fullEnvironment.front() = "CHARGE=";
        fullEnvironment.emplace_back("CHARGE=");
        REQUIRE(charge(longest, {}, fullEnvironment) == FORGE_RT_INVALID_ARGUMENT);
    }
} // namespace

void testRuntimeCommitment() {
    testAccount();
    testRepresentableAccount();
    testStackSlot();
    testRegistrationCeiling();
    testParameterCharge();
    testMaximalSections();
}
