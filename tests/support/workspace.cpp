#include "forge/runtime.h"

#include <array>
#include <charconv>
#include <cinttypes>
#include <cstdio>
#include <string_view>
#include <vector>

// NOLINTNEXTLINE(readability-identifier-naming)
extern "C" uint64_t forge_lifted_with_runtime(forge_rt_instance *, forge_rt_thread_token, uint64_t,
                                              uint64_t);

namespace {
    constexpr size_t workspaceSize = 11184;
    using Bytes = std::array<unsigned char, workspaceSize>;

    struct Input {
        uint32_t id = 0;
        Bytes bytes{};
    };

    bool readWord(FILE *file, uint32_t &value) {
        std::array<unsigned char, 4> bytes{};
        if (std::ferror(file) || std::feof(file)) {
            return false;
        }
        if (std::fread(bytes.data(), 1, bytes.size(), file) != bytes.size()) {
            return false;
        }
        value = 0;
        for (unsigned i = 0; i < bytes.size(); ++i) {
            value |= uint32_t{bytes[i]} << (8 * i);
        }
        return true;
    }

    bool parseInputs(FILE *file, std::vector<Input> &inputs) {
        std::array<char, 4> magic{};
        uint32_t count = 0;
        if (std::fread(magic.data(), 1, magic.size(), file) != magic.size() ||
            magic != std::array<char, 4>{'W', 'S', 'I', '1'} || !readWord(file, count) ||
            count == 0 || count > 16) {
            return false;
        }

        inputs.resize(count);
        for (auto &input : inputs) {
            if (!readWord(file, input.id) || std::ferror(file) || std::feof(file) ||
                std::fread(input.bytes.data(), 1, input.bytes.size(), file) != input.bytes.size()) {
                return false;
            }
        }
        if (std::ferror(file) || std::feof(file) || std::fgetc(file) != EOF || std::ferror(file)) {
            return false;
        }

        for (size_t i = 0; i < inputs.size(); ++i) {
            for (size_t j = i + 1; j < inputs.size(); ++j) {
                if (inputs[i].id == inputs[j].id) {
                    return false;
                }
            }
        }
        return true;
    }

    bool readInputs(const char *path, std::vector<Input> &inputs) {
        auto *file = std::fopen(path, "rb");
        if (!file) {
            return false;
        }
        const bool parsed = parseInputs(file, inputs);
        return std::fclose(file) == 0 && parsed;
    }

    bool printBytes(const Bytes &bytes) {
        for (auto byte : bytes) {
            if (std::printf("%02x", static_cast<unsigned>(byte)) < 0) {
                return false;
            }
        }
        return true;
    }

    class Observer {
      public:
        explicit Observer(FILE *outputReceipt) : receipt(outputReceipt) {}

        ~Observer() { close(); }

        Observer(const Observer &) = delete;
        Observer &operator=(const Observer &) = delete;

        bool status(const char *phase, forge_rt_status value) {
            if (std::fprintf(receipt, "{\"phase\":\"%s\",\"status\":%" PRIu32 "}\n", phase, value) <
                    0 ||
                std::fflush(receipt) != 0) {
                recorded = false;
            }
            return value == FORGE_RT_OK && recorded;
        }

        bool open(uint64_t rva) {
            const auto created = forge_rt_create(FORGE_RT_ABI_VERSION, &instance);
            if (!status("create", created)) {
                return false;
            }
            if (!status("thread_create", forge_rt_thread_create(instance, &thread))) {
                return false;
            }
            image = forge_lifted_image();
            if (!image || rva > image->size || workspaceSize > image->size - rva ||
                rva > UINT64_MAX - image->base ||
                workspaceSize > UINT64_MAX - (image->base + rva)) {
                return status("workspace_range", FORGE_RT_INVALID_ARGUMENT);
            }
            address = image->base + rva;
            if (address % 4 != 0) {
                return status("workspace_alignment", FORGE_RT_INVALID_ARGUMENT);
            }
            const auto registered = forge_rt_register_image(instance, image);
            attached = registered == FORGE_RT_OK;
            if (!status("register", registered)) {
                return false;
            }
            if (std::fprintf(receipt,
                             "{\"phase\":\"image\",\"base\":%" PRIu64 ",\"address\":%" PRIu64
                             ",\"size\":%zu,\"descriptor\":\"%p\",\"rows\":%" PRIu64
                             ",\"instance\":\"%p\",\"thread\":%" PRIu64 "}\n",
                             image->base, address, workspaceSize, static_cast<const void *>(image),
                             image->count, static_cast<void *>(instance), thread) < 0) {
                recorded = false;
            }
            // Metadata is borrowed only while the registration and module remain live.
            for (uint64_t i = 0; i < image->count; ++i) {
                const auto &row = image->regions[i];
                if (std::fprintf(receipt,
                                 "{\"phase\":\"row\",\"start\":%" PRIu64 ",\"size\":%" PRIu64
                                 ",\"permissions\":%" PRIu32 ",\"backing\":\"%p\"}\n",
                                 row.start, row.size, row.permissions, row.bytes) < 0) {
                    recorded = false;
                }
            }
            return recorded;
        }

        bool enter() {
            const auto result = forge_rt_enter(instance, thread, image, nullptr, &invocation);
            if (!status("enter", result)) {
                return false;
            }
            if (std::fprintf(receipt, "{\"phase\":\"invocation\",\"token\":%" PRIu64 "}\n",
                             invocation) < 0) {
                recorded = false;
            }
            return recorded;
        }

        bool leave() {
            const auto result = forge_rt_leave(instance, thread, invocation);
            if (result == FORGE_RT_OK) {
                invocation = 0;
            }
            return status("leave", result);
        }

        bool transfer(const char *phase, forge_rt_status result,
                      const forge_rt_memory_fault &fault) {
            if (result == FORGE_RT_GUEST_FAULT &&
                std::fprintf(receipt,
                             "{\"phase\":\"fault\",\"address\":%" PRIu64 ",\"access\":%" PRIu32
                             ",\"reason\":%" PRIu32 "}\n",
                             fault.address, fault.access, fault.reason) < 0) {
                recorded = false;
            }
            return status(phase, result);
        }

        bool run(const Input &input) {
            Bytes initialized{}, output{};
            forge_rt_memory_fault fault{};
            if (!enter()) {
                return false;
            }
            auto result =
                forge_rt_validate_guest(instance, thread, invocation, address, workspaceSize,
                                        FORGE_RT_READ | FORGE_RT_WRITE, &fault);
            if (!transfer("validate", result, fault)) {
                return false;
            }
            result = forge_rt_write_guest(instance, thread, invocation, address, workspaceSize,
                                          input.bytes.data(), input.bytes.size(), &fault);
            if (!transfer("initialize", result, fault)) {
                return false;
            }
            result = forge_rt_read_guest(instance, thread, invocation, address, workspaceSize,
                                         initialized.data(), initialized.size(), &fault);
            if (!transfer("initialized_read", result, fault) || initialized != input.bytes ||
                !leave()) {
                return false;
            }
            if (!status("invoke_begin", FORGE_RT_OK)) {
                return false;
            }
            // The generated adapter exclusively owns its own stack and execution activation.
            const uint64_t returned =
                forge_lifted_with_runtime(instance, thread, input.id, address);
            if (!status("invoke_return", FORGE_RT_OK) || !enter()) {
                return false;
            }
            result = forge_rt_read_guest(instance, thread, invocation, address, workspaceSize,
                                         output.data(), output.size(), &fault);
            if (!transfer("readback", result, fault) || !leave()) {
                return false;
            }
            return std::printf("WSV1 %" PRIu32 " %016" PRIx64 " ", input.id, returned) >= 0 &&
                   printBytes(initialized) && std::putchar(' ') != EOF && printBytes(output) &&
                   std::putchar('\n') != EOF && std::fflush(stdout) == 0;
        }

        bool check(const char *phase, forge_rt_status actual, forge_rt_status expected) {
            const auto result = actual == expected ? FORGE_RT_OK : FORGE_RT_INTERNAL_ERROR;
            if (std::fprintf(receipt,
                             "{\"phase\":\"%s\",\"status\":%" PRIu32 ",\"actual\":%" PRIu32
                             ",\"expected\":%" PRIu32 "}\n",
                             phase, result, actual, expected) < 0 ||
                std::fflush(receipt) != 0) {
                recorded = false;
            }
            return result == FORGE_RT_OK && recorded;
        }

        bool transferControls() {
            Bytes destination;
            destination.fill(0x79);
            const auto unchanged = destination;
            forge_rt_memory_fault fault{123, 45, 67};
            bool ok = status("set_last_error", forge_rt_set_last_error(instance, thread, 0x73519));
            ok &= check("busy_detach", forge_rt_detach_image(instance, image), FORGE_RT_BUSY);
            Bytes zeroFilled{};
            ok &= status("initial_bss",
                         forge_rt_read_guest(instance, thread, invocation, address, workspaceSize,
                                             zeroFilled.data(), zeroFilled.size(), &fault));
            ok &= check("zero_filled",
                        zeroFilled == Bytes{} ? FORGE_RT_OK : FORGE_RT_INTERNAL_ERROR, FORGE_RT_OK);
            fault = {123, 45, 67};
            ok &= check("write_capacity",
                        forge_rt_write_guest(instance, thread, invocation, address, workspaceSize,
                                             unchanged.data(), workspaceSize - 1, &fault),
                        FORGE_RT_INVALID_ARGUMENT);
            ok &= check("capacity",
                        forge_rt_read_guest(instance, thread, invocation, address, workspaceSize,
                                            destination.data(), workspaceSize - 1, &fault),
                        FORGE_RT_INVALID_ARGUMENT);
            ok &= check("bad_access",
                        forge_rt_validate_guest(instance, thread, invocation, address, 1,
                                                FORGE_RT_EXECUTE, &fault),
                        FORGE_RT_INVALID_ARGUMENT);
            ok &= check("diagnostic_unchanged",
                        fault.address == 123 && fault.access == 45 && fault.reason == 67
                            ? FORGE_RT_OK
                            : FORGE_RT_INTERNAL_ERROR,
                        FORGE_RT_OK);
            ok &= check("zero_length",
                        forge_rt_read_guest(instance, thread, invocation, UINT64_MAX, 0, nullptr, 0,
                                            &fault),
                        FORGE_RT_OK);
            ok &= check("overflow",
                        forge_rt_read_guest(instance, thread, invocation, UINT64_MAX, 2,
                                            destination.data(), destination.size(), &fault),
                        FORGE_RT_GUEST_FAULT);
            ok &= check("overflow_detail",
                        fault.address == UINT64_MAX && fault.reason == FORGE_RT_FAULT_OVERFLOW
                            ? FORGE_RT_OK
                            : FORGE_RT_INTERNAL_ERROR,
                        FORGE_RT_OK);
            ok &= check("unmapped",
                        forge_rt_read_guest(instance, thread, invocation, 0, 1, destination.data(),
                                            destination.size(), &fault),
                        FORGE_RT_GUEST_FAULT);
            bool immutable = false, crossing = false;
            for (uint64_t i = 0; i < image->count; ++i) {
                const auto &row = image->regions[i];
                if (row.size && !(row.permissions & FORGE_RT_WRITE)) {
                    immutable = true;
                    ok &= check("readonly",
                                forge_rt_write_guest(instance, thread, invocation, row.start, 1,
                                                     unchanged.data(), unchanged.size(), &fault),
                                FORGE_RT_GUEST_FAULT);
                }
                if (row.start <= address && address - row.start < row.size) {
                    // The focused fixture has a gap after its BSS interval.
                    crossing = true;
                    const auto end = row.start + row.size;
                    ok &= check("crossing",
                                forge_rt_read_guest(instance, thread, invocation, end - 1, 2,
                                                    destination.data(), destination.size(), &fault),
                                FORGE_RT_GUEST_FAULT);
                    ok &= check("crossing_write",
                                forge_rt_write_guest(instance, thread, invocation, end - 1, 2,
                                                     unchanged.data(), unchanged.size(), &fault),
                                FORGE_RT_GUEST_FAULT);
                    ok &= check("first_failure",
                                fault.address == end && fault.reason == FORGE_RT_FAULT_UNMAPPED
                                    ? FORGE_RT_OK
                                    : FORGE_RT_INTERNAL_ERROR,
                                FORGE_RT_OK);
                }
            }
            ok &= immutable && crossing && destination == unchanged;
            ok &= status("failed_write_readback",
                         forge_rt_read_guest(instance, thread, invocation, address, workspaceSize,
                                             zeroFilled.data(), zeroFilled.size(), &fault));
            ok &= check("unchanged_guest",
                        zeroFilled == Bytes{} ? FORGE_RT_OK : FORGE_RT_INTERNAL_ERROR, FORGE_RT_OK);
            return ok;
        }

        bool controls() {
            if (!enter()) {
                return false;
            }
            bool ok = transferControls();
            forge_rt_memory_fault fault{};
            forge_rt_invocation_token other = 0;
            ok &= check("busy_enter", forge_rt_enter(instance, thread, image, nullptr, &other),
                        FORGE_RT_BUSY);
            ok &= check("wrong_invocation",
                        forge_rt_read_guest(instance, thread, invocation + 1, address, 0, nullptr,
                                            0, &fault),
                        FORGE_RT_INVALID_INVOCATION);
            forge_rt_instance *foreign = nullptr;
            if (forge_rt_create(FORGE_RT_ABI_VERSION, &foreign) != FORGE_RT_OK) {
                return false;
            }
            ok &= check(
                "foreign_thread",
                forge_rt_read_guest(foreign, thread, invocation, address, 0, nullptr, 0, &fault),
                FORGE_RT_INVALID_THREAD);
            ok &= check("foreign_claim", forge_rt_register_image(foreign, image),
                        FORGE_RT_MAPPING_CONFLICT);
            ok &= status("foreign_destroy", forge_rt_destroy(foreign));
            const auto retired = invocation;
            ok &= leave();
            ok &= check(
                "retired_invocation",
                forge_rt_read_guest(instance, thread, retired, address, 0, nullptr, 0, &fault),
                FORGE_RT_INVALID_INVOCATION);
            ok &= check("repeated_leave", forge_rt_leave(instance, thread, retired),
                        FORGE_RT_INVALID_INVOCATION);
            uint32_t lastError = 0;
            ok &= status("get_last_error", forge_rt_get_last_error(instance, thread, &lastError));
            ok &= check("last_error_preserved",
                        lastError == 0x73519 ? FORGE_RT_OK : FORGE_RT_INTERNAL_ERROR, FORGE_RT_OK);
            const auto detached = forge_rt_detach_image(instance, image);
            attached = detached != FORGE_RT_OK;
            ok &= status("control_detach", detached);
            ok &= check("detached_enter", forge_rt_enter(instance, thread, image, nullptr, &other),
                        FORGE_RT_MAPPING_CONFLICT);
            ok &= check("retired_claim", forge_rt_register_image(instance, image),
                        FORGE_RT_MAPPING_CONFLICT);
            ok &= check("repeated_detach", forge_rt_detach_image(instance, image),
                        FORGE_RT_MAPPING_CONFLICT);
            return ok;
        }

        void trap() {
            if (status("invoke_begin", FORGE_RT_OK)) {
                // No recovery is attempted. The process owner retains the terminal outcome.
                static_cast<void>(forge_lifted_with_runtime(instance, thread, 0, 0));
            }
        }

        bool close() {
            bool ok = recorded;
            if (!instance) {
                return ok;
            }
            if (invocation) {
                ok = leave() && ok;
                if (invocation) {
                    // A failed leave retains its borrows. Process retirement is the fallback.
                    return false;
                }
            }
            if (attached) {
                const auto result = forge_rt_detach_image(instance, image);
                ok = status("detach", result) && ok;
                attached = result != FORGE_RT_OK;
            }
            if (thread) {
                const auto result = forge_rt_thread_destroy(instance, thread);
                ok = status("thread_destroy", result) && ok;
                if (result == FORGE_RT_OK) {
                    thread = 0;
                }
            }
            const auto result = forge_rt_destroy(instance);
            ok = status("destroy", result) && ok;
            if (result == FORGE_RT_OK) {
                instance = nullptr;
                image = nullptr;
                attached = false;
            }
            return ok;
        }

      private:
        FILE *receipt;
        forge_rt_instance *instance = nullptr;
        forge_rt_thread_token thread = 0;
        const forge_rt_image *image = nullptr;
        forge_rt_invocation_token invocation = 0;
        uint64_t address = 0;
        bool attached = false;
        bool recorded = true;
    };
} // namespace

int main(int argc, char **argv) {
    if (argc != 4 && argc != 5) {
        return 2;
    }
    const std::string_view argument(argv[1]);
    uint64_t rva = 0;
    const auto parsed = std::from_chars(argument.data(), argument.data() + argument.size(), rva);
    std::vector<Input> inputs;
    if (parsed.ec != std::errc{} || parsed.ptr != argument.data() + argument.size() ||
        !readInputs(argv[2], inputs)) {
        return 2;
    }
    auto *receipt = std::fopen(argv[3], "wb");
    if (!receipt) {
        return 2;
    }
    bool ok = false;
    {
        Observer observer(receipt);
        ok = observer.open(rva);
        if (argc == 5 && ok) {
            if (std::string_view(argv[4]) == "--controls") {
                ok = observer.controls();
            } else if (std::string_view(argv[4]) == "--trap") {
                observer.trap();
                ok = false;
            } else {
                ok = false;
            }
        }
        for (const auto &input : inputs) {
            if (argc == 5 || !ok) {
                break;
            }
            ok = observer.run(input);
        }
        ok = observer.close() && ok;
    }
    const bool closed = std::fclose(receipt) == 0;
    return ok && closed ? 0 : 2;
}
