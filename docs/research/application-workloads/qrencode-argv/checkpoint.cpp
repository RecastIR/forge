// Native host fixture only. A synthetic process lends memory to checked CRT calls.
// The dispatch below records two table selections. No guest address is executed.
#include "allocation_injection.h"
#include "compat/process_state.h"
#include "core/instance.h"
#include "runtime_process.cpp"

#include <algorithm>
#include <exception>
#include <vector>

namespace {
    using forge::runtime::AllocationId;
    using integers::Guest;
    constexpr uint64_t imageBase = 0x140000000;
    constexpr uint64_t envOut = imageBase + 0x24028, vectorOut = envOut + 8, countOut = envOut + 16;
    constexpr uint64_t guard = imageBase + 0x27de0, table = imageBase + 0x2a000;
    constexpr uint64_t s = FORGE_RT_ENTRY_RSP - 48 - 192, savedN = s + 8, savedV = s + 16;
    constexpr uint64_t outputName = s - 32, inputName = s - 40;
    constexpr uint64_t crtSlot = imageBase + 0x29338, envSlot = imageBase + 0x29348;
    constexpr const char *arguments[]{"item", "-MM", "--size=7", "ASCII"};
    constexpr size_t count = std::size(arguments) + 1;
    using Slots = std::array<uint64_t, count + 1>;

    std::string_view argument(size_t i) { return i ? arguments[i - 1] : qrProgram; }

    enum class Scenario : uint8_t {
        Complete,
        NoArgs,
        NoVector,
        NoString,
        NoHandler,
        ReuseString,
        ReuseCrt,
        OneByteName,
        FullName
    };

    bool boundary(Scenario scenario) {
        return scenario == Scenario::OneByteName || scenario == Scenario::FullName;
    }

    // Borrow under the lock. A later malloc or free may invalidate the record.
    AllocationId block(const Guest &guest, uint64_t start, size_t size) {
        using namespace forge::runtime;
        const std::lock_guard lock(guest.instance->mutex);
        const auto *allocation = guest.instance->addressSpace.allocationAt(start);

        if (!allocation || allocation->base != start || allocation->size != size ||
            allocation->kind != AllocationKind::HeapBlock ||
            allocation->owner != AllocationOwner::Heap ||
            allocation->release != ReleaseRule::HeapFree) {
            return {};
        }

        return allocation->id;
    }

    template <typename T> void store(const Guest &guest, uint64_t address, T value) {
        guest.write(address, &value, sizeof(value));
    }

    uint64_t request(const Guest &guest, size_t size, bool fail = false) {
        uint64_t address = UINT64_MAX;
        forge::test::rejectAllocations(fail);
        const auto status = forge_rt_msvcrt_malloc(guest.instance, guest.thread, size, &address);
        forge::test::rejectAllocations(false);
        REQUIRE(status == FORGE_RT_OK);
        REQUIRE(fail ? !address : address && block(guest, address, size).value);
        return address;
    }

    void checkProbes(const Guest &guest) {
        const auto check = [&](uint64_t address, uint32_t reason, uint64_t prefix = 0) {
            forge_rt_memory_fault fault{};
            const auto status =
                forge_rt_validate_guest(guest.instance, guest.thread, guest.token, address, 8,
                                        FORGE_RT_READ | FORGE_RT_WRITE, &fault);
            if (reason) {
                REQUIRE(status == FORGE_RT_GUEST_FAULT && fault.reason == reason &&
                        fault.address == address + prefix);
            } else {
                REQUIRE(status == FORGE_RT_OK);
            }
        };

        check(0x70000b60, FORGE_RT_FAULT_STACK);
        store(guest, 0x70000b60, uint32_t{0});
        check(0x70000b60, FORGE_RT_FAULT_STACK, 4);
        store(guest, 0x70000b64, uint32_t{0});
        check(0x70000b60, 0);
        check(0x6ffffdb0, FORGE_RT_FAULT_UNMAPPED);
        check(0x6ffffd70, FORGE_RT_FAULT_UNMAPPED);
    }

    void initialize(forge_rt_execution *view, uint64_t targetVA) noexcept {
        if (targetVA == imageBase + 0x1010) {
            REQUIRE(!view->registers[0]);
            view->registers[0] = 1;
            return;
        }

        REQUIRE(view->registers[0] == 1 && targetVA == imageBase + 0x1130);
        view->registers[0] = 2;
        const bool fail = view->rcx == static_cast<uint64_t>(Scenario::NoArgs);
        int32_t result = 71;
        forge_rt_memory_fault fault{};
        forge::test::rejectAllocations(fail);
        const auto status =
            forge_rt_msvcrt_getmainargs(view->instance, view->thread, countOut, vectorOut, envOut,
                                        0, imageBase + 0x24018, &result, &fault);
        forge::test::rejectAllocations(false);
        REQUIRE(status == FORGE_RT_OK && result == (fail ? -1 : 0));
    }

    void tables(forge_rt_execution *view, const Guest &guest) {
        store(guest, table + 0x20, imageBase + 0x1010);
        store(guest, table + 8, imageBase + 0x1130);
        forge_rt_memory_fault fault{};
        for (const auto first : {table + 0x18, table}) {
            REQUIRE(forge_rt_msvcrt_initterm(guest.instance, guest.thread, first, first + 16,
                                             &fault, initialize) == FORGE_RT_OK);
        }
        REQUIRE(view->registers[0] == 2);
    }

    void registrations(const Guest &guest, bool fail) {
        REQUIRE(!guest.read<uint32_t>(guard));
        store(guest, guard, uint32_t{1});

        for (const auto handler : {imageBase + 0x1520, imageBase + 0xc430}) {
            uint64_t registered = UINT64_MAX;
            forge::test::rejectAllocations(fail);
            const auto status = forge_rt_msvcrt_onexit(guest.instance, guest.thread, handler,
                                                       &registered, imageBase + 0x14f4);
            forge::test::rejectAllocations(false);
            REQUIRE(status == FORGE_RT_OK && registered == (fail ? 0 : handler));
        }

        const auto &registry = guest.instance->windows->termination;
        REQUIRE(!registry.dispatched && registry.entries.size() == (fail ? 0u : 2u));
        if (fail) {
            uint32_t error = 0;
            REQUIRE(forge_rt_get_last_error(guest.instance, guest.thread, &error) == FORGE_RT_OK);
            REQUIRE(guest.read<int32_t>(guest.cell) == 12 && error == 8);
        }
    }

    struct Handoff {
        uint64_t vector;
        AllocationId id;
        Slots strings{};
        std::array<AllocationId, count> ids{};
        std::array<size_t, count> sizes{};

        bool intactString(const Guest &guest, size_t i) const {
            const auto text = argument(i);
            if (!ids[i].value || sizes[i] != text.size() + 1 ||
                block(guest, strings[i], sizes[i]) != ids[i]) {
                return false;
            }

            for (size_t j = 0; j < text.size(); ++j) {
                if (guest.read<char>(strings[i] + j) != text[j]) {
                    return false;
                }
            }
            return !guest.read<char>(strings[i] + text.size());
        }

        bool valid(const Guest &guest) const {
            if (guest.read<int32_t>(savedN) != count || guest.read<uint64_t>(savedV) != vector ||
                block(guest, vector, sizeof(Slots)) != id) {
                return false;
            }

            const auto slots = guest.read<Slots>(vector);
            if (slots.back() || slots[0] != strings[0] ||
                !std::is_permutation(slots.begin() + 1, slots.end() - 1, strings.begin() + 1)) {
                return false;
            }

            for (size_t i = 0; i < count; ++i) {
                if (!intactString(guest, i)) {
                    return false;
                }
            }

            return true;
        }
    };

    bool copyStrings(const Guest &guest, uint64_t crt, Handoff &state, bool fail) {
        forge_rt_memory_fault fault{};
        for (size_t i = 0; i < count; ++i) {
            const auto source = guest.read<uint64_t>(crt + 8 * i);
            const auto expected = argument(i);
            uint64_t length = 0, copied = 1;
            REQUIRE(forge_rt_msvcrt_strlen(guest.instance, guest.thread, source, &length, &fault) ==
                    FORGE_RT_OK);
            REQUIRE(length == expected.size());
            const auto size = length + 1;
            const auto dest = request(guest, size, fail && i == 2);
            store(guest, state.vector + 8 * i, dest);
            const auto status = forge_rt_msvcrt_memcpy(guest.instance, guest.thread, dest, source,
                                                       size, &copied, &fault);
            if (!dest) {
                REQUIRE(status == FORGE_RT_GUEST_FAULT && !fault.address && copied == 1);
                REQUIRE(guest.read<uint64_t>(vectorOut) == crt);
                return false;
            }

            REQUIRE(status == FORGE_RT_OK && copied == dest);
            state.strings[i] = dest;
            state.sizes[i] = size;
            state.ids[i] = block(guest, dest, size);
            REQUIRE(state.intactString(guest, i));
        }
        return true;
    }

    void replace(const Guest &guest, uint64_t address, size_t size, AllocationId old,
                 uint64_t borrow) {
        REQUIRE(borrow >= address && borrow - address < size);
        REQUIRE(forge_rt_msvcrt_free(guest.instance, guest.thread, address) == FORGE_RT_OK);
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_validate_guest(guest.instance, guest.thread, guest.token, borrow, 1,
                                        FORGE_RT_READ, &fault) == FORGE_RT_GUEST_FAULT);
        REQUIRE(fault.reason == FORGE_RT_FAULT_UNMAPPED && fault.address == borrow);
        REQUIRE(request(guest, size) == address && block(guest, address, size) != old);
    }

    void originalVector(const Guest &guest, const Handoff &state) {
        // Follow the DLL binding used by the warning path, not the image global.
        constexpr size_t bytes = [] {
            size_t size = sizeof(Slots) + sizeof(qrProgram);
            for (const auto *word : arguments) {
                size += std::string_view(word).size() + 1;
            }
            return size;
        }();
        const auto cell = guest.read<uint64_t>(crtSlot);
        const auto crt = guest.read<uint64_t>(cell);
        const auto program = guest.read<uint64_t>(crt);
        REQUIRE(program == crt + sizeof(Slots) && program != state.strings[0]);
        const auto id = block(guest, crt, bytes);
        REQUIRE(id.value && id != state.id);
        const auto contents = guest.read<std::array<uint8_t, bytes>>(crt);
        replace(guest, crt, bytes, id, program);
        store(guest, crt, contents);
        REQUIRE(guest.read<uint64_t>(cell) == crt && guest.read<uint64_t>(crt) == program);
        REQUIRE(block(guest, crt, bytes) != id && state.valid(guest));
    }

    void reentry(const Guest &guest, const Handoff &state, Scenario scenario) {
        REQUIRE(state.valid(guest));
        const auto &strings = state.strings;
        // At this alignment the next allocation happens to be readable at V[n+1].
        const auto after = state.vector + sizeof(Slots);
        REQUIRE(after == strings[0] && guest.read<uint64_t>(after) != 0);
        REQUIRE(block(guest, after, state.sizes[0]) == state.ids[0] && state.ids[0] != state.id);
        forge_rt_memory_fault fault{};
        uint64_t pos = 0;
        REQUIRE(forge_rt_msvcrt_strchr(guest.instance, guest.thread, strings[3], '=', &pos,
                                       &fault) == FORGE_RT_OK);
        REQUIRE(pos == strings[3] + 6);
        int32_t value = 0;
        REQUIRE(forge_rt_msvcrt_atoi(guest.instance, guest.thread, pos + 1, &value, &fault) ==
                FORGE_RT_OK);
        REQUIRE(value == 7 && state.valid(guest));

        // Stand-ins for retained optarg values, one whole word and one suffix.
        store(guest, outputName, strings[1]);
        store(guest, inputName, strings[4] + 1);
        store(guest, s - 68, int32_t{4});
        store(guest, s - 52, int32_t{'s'});
        store(guest, imageBase + 0x2404c, int32_t{1});
        store(guest, state.vector + 8, strings[2]);
        store(guest, state.vector + 16, strings[1]);
        REQUIRE(forge_rt_msvcrt_stricmp(guest.instance, guest.thread, strings[4], strings[4],
                                        &value, &fault) == FORGE_RT_OK);
        REQUIRE(value == 0 && state.valid(guest));
        REQUIRE(guest.read<uint64_t>(outputName) == strings[1]);
        REQUIRE(guest.read<uint64_t>(inputName) == strings[4] + 1);
        REQUIRE(guest.read<char>(guest.read<uint64_t>(outputName)) == 'i');
        REQUIRE(guest.read<char>(guest.read<uint64_t>(inputName)) == 'S');

        // Perturb only the image copies after the stack saves.
        store(guest, vectorOut, uint64_t{0});
        store(guest, countOut, int32_t{0});
        REQUIRE(state.valid(guest));
        for (auto last : {savedN + 3, savedV + 7, state.vector + sizeof(Slots) - 1,
                          strings[4] + state.sizes[4] - 1, strings[4] + 1}) {
            const auto byte = guest.read<uint8_t>(last);
            store(guest, last, static_cast<uint8_t>(byte ^ 1u));
            REQUIRE(!state.valid(guest));
            store(guest, last, byte);
        }

        store(guest, state.vector + 8, strings[1]);
        REQUIRE(!state.valid(guest));
        store(guest, state.vector + 8, strings[2]);
        REQUIRE(state.valid(guest));
        if (scenario == Scenario::ReuseCrt) {
            originalVector(guest, state);
            return;
        }

        const auto slots = guest.read<Slots>(state.vector);
        if (scenario == Scenario::ReuseString) {
            replace(guest, strings[4], state.sizes[4], state.ids[4],
                    guest.read<uint64_t>(inputName));
            guest.write(strings[4], arguments[3], state.sizes[4]);
            REQUIRE(block(guest, state.vector, sizeof(Slots)) == state.id);
        } else {
            replace(guest, state.vector, sizeof(Slots), state.id, guest.read<uint64_t>(savedV));
            store(guest, state.vector, slots);
        }

        REQUIRE(guest.read<Slots>(state.vector) == slots && !slots.back() && !state.valid(guest));
    }

    void inspectHandoff(forge_rt_execution *view) {
        const Guest guest{*view};
        const auto teb = forge_rt_primary_teb(view);
        REQUIRE(teb && guest.read<uint64_t>(teb + 0x30) == teb);
        REQUIRE(guest.read<uint64_t>(teb + 8) == FORGE_RT_STACK_BASE + FORGE_RT_STACK_SIZE);
        REQUIRE(guest.read<uint64_t>(teb + 16) == FORGE_RT_STACK_BASE);
        const auto scenario = static_cast<Scenario>(view->rcx);
        tables(view, guest);
        checkProbes(guest);

        const auto n = guest.read<int32_t>(countOut);
        const auto crt = guest.read<uint64_t>(vectorOut);
        const auto dll = guest.read<uint64_t>(crtSlot);
        REQUIRE(dll && guest.read<uint64_t>(dll) == crt);
        if (boundary(scenario)) {
            REQUIRE(n == (scenario == Scenario::OneByteName ? 16383 : 16373));
            const auto slots = 8 * static_cast<uint64_t>(n);
            REQUIRE(block(guest, crt, slots + 8 + 32767).value);
            REQUIRE(guest.read<uint64_t>(crt + slots - 8) == crt + slots + 8 + 32764);
            REQUIRE(!guest.read<uint64_t>(crt + slots));
            return;
        }

        if (scenario == Scenario::NoArgs) {
            REQUIRE(!n && !crt && !guest.read<uint64_t>(envOut) &&
                    guest.read<int32_t>(guest.cell) == 12);
            const auto empty = request(guest, 8);
            store(guest, empty, uint64_t{0});
            store(guest, vectorOut, empty);
            REQUIRE(guest.read<uint64_t>(vectorOut) && !guest.read<int32_t>(countOut));
            return;
        }

        REQUIRE(n == count && crt && !guest.read<Slots>(crt).back());
        const auto v = request(guest, sizeof(Slots), scenario == Scenario::NoVector);
        if (!v) {
            forge_rt_memory_fault fault{};
            REQUIRE(forge_rt_validate_guest(guest.instance, guest.thread, guest.token, v, 8,
                                            FORGE_RT_WRITE, &fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(!fault.address && fault.reason == FORGE_RT_FAULT_UNMAPPED);
            REQUIRE(guest.read<uint64_t>(vectorOut) == crt);
            return;
        }

        Handoff state{v, block(guest, v, sizeof(Slots))};
        const bool failed = scenario == Scenario::NoString;
        REQUIRE(copyStrings(guest, crt, state, failed) == !failed);
        if (failed) {
            return;
        }

        // Require an explicit terminator even with nonzero initial contents.
        store(guest, v + 8 * count, uint64_t{UINT64_MAX});
        REQUIRE(guest.read<Slots>(v).back() == UINT64_MAX);
        store(guest, v + 8 * count, uint64_t{0});
        store(guest, vectorOut, v);
        registrations(guest, scenario == Scenario::NoHandler);
        const auto loaded = guest.read<int32_t>(countOut);
        const auto cell = guest.read<uint64_t>(envSlot);
        REQUIRE(cell && cell + 16 == dll && guest.read<uint64_t>(envOut));
        REQUIRE(guest.read<uint64_t>(cell) == guest.read<uint64_t>(envOut));
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_validate_guest(guest.instance, guest.thread, guest.token, envSlot, 8,
                                        FORGE_RT_WRITE, &fault) == FORGE_RT_GUEST_FAULT);
        REQUIRE(fault.address == envSlot && fault.reason == FORGE_RT_FAULT_PERMISSION);
        store(guest, cell, guest.read<uint64_t>(envOut));
        store(guest, savedN + 4, uint32_t{0x5a5a5a5a});
        store(guest, savedN, loaded);
        store(guest, savedV, guest.read<uint64_t>(vectorOut));
        REQUIRE(guest.read<uint32_t>(savedN + 4) == 0x5a5a5a5a);
        REQUIRE(guest.read<uint32_t>(guard) == 1 && guest.read<uint64_t>(dll) == crt);
        REQUIRE(crt != v && guest.read<Slots>(v) == state.strings);
        reentry(guest, state, scenario);
    }

    void run(Scenario scenario) {
        constexpr forge_rt_import services[]{
            {"msvcrt.dll", "_initterm"}, {"msvcrt.dll", "__getmainargs"}, {"msvcrt.dll", "malloc"},
            {"msvcrt.dll", "strlen"},    {"msvcrt.dll", "memcpy"},        {"msvcrt.dll", "free"},
            {"msvcrt.dll", "_errno"},    {"msvcrt.dll", "_onexit"},       {"msvcrt.dll", "strchr"},
            {"msvcrt.dll", "atoi"},      {"msvcrt.dll", "_stricmp"}};
        constexpr forge_rt_data_import cells[]{{0x29338, FORGE_RT_CRT_ARGV},
                                               {0x29348, FORGE_RT_CRT_INITENV}};
        constexpr auto rw = FORGE_RT_READ | FORGE_RT_WRITE;
        const forge_rt_backing storage{88, nullptr, nullptr, 0};
        const forge_rt_region_template views[]{{imageBase + 0x24018, 4, 0, 28, rw},
                                               {envOut, 20, 0, 0, rw},
                                               {imageBase + 0x2404c, 4, 0, 20, rw},
                                               {guard, 4, 0, 24, rw},
                                               {crtSlot, 8, 0, 32, FORGE_RT_READ},
                                               {envSlot, 8, 0, 40, FORGE_RT_READ},
                                               {table, 40, 0, 48, rw}};
        const auto entry = [](forge_rt_execution *view) {
            inspectHandoff(view);
            view->result = {FORGE_RT_RETURNED, FORGE_RT_OK, view->rcx, {}, 0};
        };
        const forge_rt_crt_artifact descriptor{
            {{FORGE_RT_CRT_ARTIFACT_VERSION, imageBase, 0x8a000, 0x14d0, 0x14d0, &storage, 1, views,
              std::size(views), services, std::size(services), entry},
             "qrencode.exe"},
            cells,
            std::size(cells)};
        const char *environment[]{"FORGE=example"};
        forge_rt_process_startup params{qrProgram, std::size(arguments), arguments,
                                        std::size(environment), environment};
        std::vector<const char *> words;
        const auto process = create();
        if (boundary(scenario)) {
            const bool shortName = scenario == Scenario::OneByteName;
            words.assign(shortName ? 16383u : 16373u, "x");
            params = {shortName ? "x" : qrProgram, words.size(), words.data(), 0, nullptr};
            // 32,767 bytes before the NUL. Losing one one-letter word frees two bytes.
            REQUIRE(forge_rt_process_register_with_startup(process.get(),
                                                           &descriptor.named.artifact,
                                                           &params) == FORGE_RT_INVALID_ARGUMENT);
            expectState(process.get(), FORGE_RT_PROCESS_CREATED);
            --params.argumentCount;
            words[params.argumentCount - 1] = "xx";
        }

        REQUIRE(forge_rt_process_register_with_startup(process.get(), &descriptor.named.artifact,
                                                       &params) == FORGE_RT_OK);
        const forge_rt_entry_inputs inputs{static_cast<uint64_t>(scenario), 0};
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process.get(), &inputs, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == FORGE_RT_RETURNED && result.status == FORGE_RT_OK &&
                result.value == inputs.rcx);
    }
} // namespace

int main() try {
    for (const auto scenario : {Scenario::Complete, Scenario::NoArgs, Scenario::NoVector,
                                Scenario::NoString, Scenario::NoHandler, Scenario::ReuseString,
                                Scenario::ReuseCrt, Scenario::OneByteName, Scenario::FullName}) {
        const auto before = forge::test::liveAllocations();
        run(scenario);
        REQUIRE(forge::test::liveAllocations() == before);
    }
    std::puts("9 host processes, 4 failure scenarios, 2 count limits, 3 distinct allocation reuse "
              "checks");
    return 0;
} catch (const std::exception &error) {
    std::fprintf(stderr, "host checkpoint failed: %s\n", error.what());
    return 1;
}
