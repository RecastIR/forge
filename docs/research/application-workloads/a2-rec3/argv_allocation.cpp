// Host-only allocation and slot checks for the Debug startup and permutation study.
// Reuse the process owner and checked accessors. No translation or guest entry is loaded.
#include "core/instance.h"
#include "runtime_process.cpp"

#include <algorithm>
#include <numeric>
#include <span>
#include <vector>

namespace {
    using forge::runtime::AllocationId;
    using forge::runtime::AllocationKind;
    using integers::Guest;

    constexpr uint64_t target = base + 0x1c1e0;
    constexpr uint64_t info = base + 0x24018;
    constexpr uint64_t env = base + 0x24028, vectorSlot = base + 0x24030,
                       countSlot = base + 0x24038;
    constexpr uint64_t mainRsp = FORGE_RT_ENTRY_RSP - 48 - 192;
    constexpr uint64_t savedCount = mainRsp + 8, savedVector = mainRsp + 16;
    constexpr uint64_t canary = base + 0x1aa50;

    enum class Restart : uint8_t { None, ZeroIndex, ResetFlag };

    struct Range {
        int32_t a, b, c;
        friend bool operator==(Range, Range) = default;
    };

    struct Call {
        uint32_t site;
        Range range;
    };

    struct Example {
        std::span<const char *const> args;
        std::span<const Call> calls;
        Restart restart = Restart::None;
    };

    constexpr const char *nextItem[]{"item", "-M", "tail"};
    constexpr const char *end[]{"item", "-M"};
    constexpr const char *marker[]{"item", "--"};
    constexpr const char *pending[]{"item", "-M", "--"};
    constexpr const char *again[]{"item", "-M", "tail", "-M", "--"};
    constexpr const char *words[]{"x", "x", "x", "x", "--"};
    constexpr const char *cluster[]{"item", "-MM", "tail", "--"};
    constexpr Call middle[]{{0xdaf0, {1, 2, 3}}}, last[]{{0xddb5, {1, 2, 3}}};
    constexpr Call firstMarker[]{{0xde32, {1, 2, 3}}}, afterOption[]{{0xde32, {1, 2, 4}}};
    constexpr Call repeated[]{middle[0], {0xde32, {2, 4, 6}}};
    constexpr Call allInterior[]{{0xde32, {1, 5, 6}}};
    constexpr Call fromStart[]{middle[0], {0xde32, {2, 4, 5}}};
    constexpr Call fromCurrent[]{{0xde32, {3, 4, 5}}};
    constexpr Example examples[]{{nextItem, middle},
                                 {end, last},
                                 {marker, firstMarker},
                                 {pending, afterOption},
                                 {again, repeated},
                                 {words, allInterior},
                                 {cluster, fromStart, Restart::ZeroIndex},
                                 {cluster, fromCurrent, Restart::ResetFlag},
                                 {{}, {}}};

    // Copy the ID while locked. Allocation records can move even on a later malloc.
    AllocationId identity(const Guest &guest, uint64_t address, uint64_t size) {
        const std::lock_guard lock(guest.instance->mutex);
        const auto *record = guest.instance->addressSpace.allocationAt(address);

        if (!record || record->kind != AllocationKind::HeapBlock || record->base != address ||
            record->size != size) {
            return {};
        }

        return record->id;
    }

    uint64_t allocate(const Guest &guest, uint64_t bytes) {
        uint64_t result = 0;
        REQUIRE(forge_rt_msvcrt_malloc(guest.instance, guest.thread, bytes, &result) ==
                FORGE_RT_OK);
        REQUIRE(result && identity(guest, result, bytes).value);
        return result;
    }

    // d530, d560, d563 and d566. Compare the resulting slots with std::rotate separately.
    void rotateSlots(const Guest &guest, uint64_t address, Range range, int32_t count) {
        const auto [a, b, c] = range;
        REQUIRE(1 <= a && a < b && b < c && c <= count && count <= 32767);
        const auto cycles = std::gcd(b - a, c - b);
        const auto slot = [&](int32_t index) {
            REQUIRE(a <= index && index < c);
            return address + 8 * static_cast<uint64_t>(index);
        };

        for (int32_t j = b; j < b + cycles; ++j) {
            int32_t i = j;
            auto value = guest.read<uint64_t>(slot(j));

            for (int32_t k = 0; k < (c - a) / cycles; ++k) {
                i = i < b ? i + (c - b) : i - (b - a);
                const auto next = guest.read<uint64_t>(slot(i));
                guest.write(slot(i), &value, sizeof(value));
                guest.write(slot(j), &next, sizeof(next));
                value = next;
            }

            REQUIRE(i == j);
        }
    }

    struct Vector {
        uint64_t crt, address, size;
        AllocationId id;
        int32_t count;
        std::vector<uint64_t> original, expected;

        bool valid(const Guest &guest) const {
            const auto current = guest.read<uint64_t>(savedVector);
            return guest.read<int32_t>(savedCount) == count && current == address &&
                   identity(guest, current, size) == id &&
                   !guest.read<uint64_t>(current + size - 8);
        }
    };

    Vector publish(const Guest &guest, const Example &example) {
        forge_rt_memory_fault fault{};
        int32_t result = -1;
        const int32_t mode = 0;
        guest.write(info, &mode, sizeof(mode));
        REQUIRE(forge_rt_msvcrt_getmainargs(guest.instance, guest.thread, countSlot, vectorSlot,
                                            env, 0, info, &result, &fault) == FORGE_RT_OK &&
                result == 0);
        const auto n = guest.read<int32_t>(countSlot);
        REQUIRE(n > 0 && static_cast<size_t>(n) == example.args.size() + 1);
        const auto bytes = 8 * (example.args.size() + 2);
        const auto crt = guest.read<uint64_t>(vectorSlot);
        REQUIRE(crt && guest.read<uint64_t>(guest.read<uint64_t>(argvSlot)) == crt &&
                !guest.read<uint64_t>(crt + bytes - 8));

        auto total = bytes + sizeof(qrProgram);
        for (const char *arg : example.args) {
            total += std::strlen(arg) + 1;
        }

        const auto crtId = identity(guest, crt, total);
        REQUIRE(crtId.value);
        const auto v = allocate(guest, bytes);
        const auto id = identity(guest, v, bytes);
        REQUIRE(crt != v && crtId != id);
        Vector block{crt, v, bytes, id, n, {}, {}};

        for (uint64_t offset = 0; offset < bytes - 8; offset += 8) {
            const auto source = guest.read<uint64_t>(crt + offset);
            uint64_t length = 0, copied = 0;
            REQUIRE(forge_rt_msvcrt_strlen(guest.instance, guest.thread, source, &length, &fault) ==
                    FORGE_RT_OK);
            const std::string_view arg = offset ? example.args[offset / 8 - 1] : qrProgram;
            REQUIRE(length == arg.size());
            const auto dest = allocate(guest, length + 1);
            guest.write(v + offset, &dest, sizeof(dest));
            REQUIRE(forge_rt_msvcrt_memcpy(guest.instance, guest.thread, dest, source, length + 1,
                                           &copied, &fault) == FORGE_RT_OK &&
                    copied == dest);
            for (size_t k = 0; k < length; ++k) {
                REQUIRE(guest.read<char>(dest + k) == arg[k]);
            }

            REQUIRE(!guest.read<char>(dest + length));
            block.original.push_back(source);
            block.expected.push_back(dest);
        }

        REQUIRE(identity(guest, crt, total) == crtId && identity(guest, v, bytes) == id);
        const uint64_t zero = 0;
        guest.write(v + bytes - 8, &zero, sizeof(zero));
        guest.write(vectorSlot, &v, sizeof(v));
        return block;
    }

    // Independent witnesses for only ordinary words, -M clusters and --.
    // Read the copied arguments, including after re-entry. No libc option parser.
    struct Cursor {
        int32_t i = 1, a = -1, b = -1;
        uint64_t offset = 1;

        // Return true only on end of input or the explicit marker.
        template <typename Visit>
        bool step(const Guest &guest, const Vector &block, Restart &restart, Visit &visit) {
            REQUIRE(block.valid(guest));
            const auto n = guest.read<int32_t>(savedCount);
            const auto current = guest.read<uint64_t>(savedVector);
            REQUIRE(1 <= i && i <= n);

            if (i == n) {
                REQUIRE(restart == Restart::None);
                if (b != -1) {
                    visit(0xddb5, Range{a, b, i});
                }
                return true;
            }

            const auto arg = guest.read<uint64_t>(current + 8 * static_cast<uint64_t>(i));
            if (guest.read<char>(arg) != '-') {
                if (a == -1) {
                    a = i;
                } else if (b != -1) {
                    visit(0xdaf0, Range{a, b, i});
                    a = i - (b - a);
                    b = -1;
                }

                ++i;
                return false;
            }

            if (a != -1 && b == -1) {
                b = i;
            }

            const auto letter = guest.read<char>(arg + offset);
            if (letter == '-') {
                REQUIRE(restart == Restart::None && offset == 1 && !guest.read<char>(arg + 2));
                if (b != -1) {
                    visit(0xde32, Range{a, b, i + 1});
                }
                return true;
            }

            REQUIRE(letter == 'M');
            ++offset;
            if (!guest.read<char>(arg + offset)) {
                ++i;
                offset = 1;
            } else if (restart != Restart::None) {
                // Mid-cluster, b can equal i. Both resets discard the pending pair.
                REQUIRE(a >= 1 && b == i);
                *this = Cursor{restart == Restart::ZeroIndex ? 1 : i};
                restart = Restart::None;
            }
            return false;
        }
    };

    template <typename Visit>
    void scan(const Guest &guest, const Vector &block, Restart restart, Visit visit) {
        Cursor cursor;

        for (int attempt = 0; attempt < 32; ++attempt) {
            if (cursor.step(guest, block, restart, visit)) {
                return;
            }
        }

        REQUIRE(false);
    }

    void inspectVector(forge_rt_execution *execution) {
        const Guest guest(*execution);
        const auto pointer = [&](uint64_t address) { return guest.read<uint64_t>(address); };
        const auto put = [&](uint64_t address, uint64_t value) {
            guest.write(address, &value, sizeof(value));
        };
        REQUIRE(execution->rcx < std::size(examples));
        const auto &example = examples[execution->rcx];
        const auto cell = pointer(argvSlot);
        REQUIRE(cell && !pointer(cell));
        put(target, canary);

        auto block = publish(guest, example);
        auto &[crt, v, bytes, id, n, original, expected] = block;
        const auto published = [&] {
            return guest.read<int32_t>(countSlot) == n && pointer(vectorSlot) == v &&
                   identity(guest, v, bytes) == id;
        };
        REQUIRE(published());
        put(vectorSlot, crt);
        REQUIRE(!published());
        put(vectorSlot, v);
        put(pointer(base + 24), pointer(env));
        REQUIRE(published());

        const auto count = guest.read<int32_t>(countSlot);
        guest.write(savedCount, &count, sizeof(count));
        put(savedVector, pointer(vectorSlot));

        size_t seen = 0;
        scan(guest, block, example.restart, [&](uint32_t site, Range range) {
            REQUIRE(seen < example.calls.size());
            const auto &call = example.calls[seen++];
            REQUIRE(call.site == site && call.range == range);
            REQUIRE(block.valid(guest));
            rotateSlots(guest, pointer(savedVector), range, guest.read<int32_t>(savedCount));
            std::rotate(expected.begin() + range.a, expected.begin() + range.b,
                        expected.begin() + range.c);

            REQUIRE(block.valid(guest) && pointer(target) == canary && pointer(vectorSlot) == v);
            REQUIRE(pointer(argvSlot) == cell && pointer(cell) == crt && !pointer(crt + bytes - 8));
            for (size_t i = 0; i < expected.size(); ++i) {
                REQUIRE(pointer(crt + 8 * i) == original[i]);
                REQUIRE(pointer(v + 8 * i) == expected[i]);
            }
        });
        REQUIRE(seen == example.calls.size());

        put(savedVector, crt);
        REQUIRE(!block.valid(guest));
        put(savedVector, v);
        const int32_t wrong = n + 1;
        guest.write(savedCount, &wrong, sizeof(wrong));
        REQUIRE(!block.valid(guest));
        guest.write(savedCount, &count, sizeof(count));
        put(v + bytes - 8, crt);
        REQUIRE(!block.valid(guest));
        put(v + bytes - 8, 0);
        REQUIRE(block.valid(guest));

        // The stack still holds the same bits, even after a new block takes this address.
        REQUIRE(forge_rt_msvcrt_free(guest.instance, guest.thread, v) == FORGE_RT_OK);
        REQUIRE(!block.valid(guest));
        const auto replacement = allocate(guest, bytes);
        REQUIRE(replacement == v && identity(guest, replacement, bytes) != id);
        put(replacement + bytes - 8, 0);
        REQUIRE(!block.valid(guest));

        uint64_t refused = 1;
        REQUIRE(forge_rt_msvcrt_malloc(guest.instance, guest.thread, UINT64_MAX, &refused) ==
                    FORGE_RT_OK &&
                !refused);
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, example.calls.size(), {}, 0};
    }

    void runExample(size_t index) {
        constexpr forge_rt_import services[]{{"msvcrt.dll", "__getmainargs"},
                                             {"msvcrt.dll", "malloc"},
                                             {"msvcrt.dll", "strlen"},
                                             {"msvcrt.dll", "memcpy"},
                                             {"msvcrt.dll", "free"}};
        constexpr forge_rt_data_import data[]{{24, FORGE_RT_CRT_INITENV}, {32, FORGE_RT_CRT_ARGV}};
        const forge_rt_backing storage{48, nullptr, nullptr, 0};
        const forge_rt_region_template views[]{{base + 24, 16, 0, 0, FORGE_RT_READ},
                                               {target, 8, 0, 16, FORGE_RT_READ | FORGE_RT_WRITE},
                                               {info, 4, 0, 24, FORGE_RT_READ | FORGE_RT_WRITE},
                                               {env, 20, 0, 28, FORGE_RT_READ | FORGE_RT_WRITE}};
        const forge_rt_crt_artifact descriptor{
            {{FORGE_RT_CRT_ARTIFACT_VERSION, base, 0x25000, 48, 48, &storage, 1, views,
              std::size(views), services, std::size(services), inspectVector},
             "qrencode.exe"},
            data,
            std::size(data)};
        const auto &example = examples[index];
        const forge_rt_process_startup startup{qrProgram, example.args.size(), example.args.data(),
                                               0, nullptr};
        const auto process = create();
        REQUIRE(forge_rt_process_register_with_startup(process.get(), &descriptor.named.artifact,
                                                       &startup) == FORGE_RT_OK);
        const forge_rt_entry_inputs inputs{index, 0};
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process.get(), &inputs, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == FORGE_RT_RETURNED && result.status == FORGE_RT_OK &&
                result.value == example.calls.size());
    }
} // namespace

int main() {
    checkCrtArguments();
    checkManagedMargins();
    size_t rotations = 0, resets = 0;
    for (size_t index = 0; index < std::size(examples); ++index) {
        runExample(index);
        rotations += examples[index].calls.size();
        resets += examples[index].restart != Restart::None;
    }

    std::printf("CRT arguments and margins passed, %zu vectors, %zu rotations, %zu resets, "
                "%zu stale IDs refused\n",
                std::size(examples), rotations, resets, std::size(examples));
}
