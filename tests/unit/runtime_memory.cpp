#include <forge/runtime.h>

#include "../../runtime/src/core/instance.h"
#include "forge/service_memory.h"

#include <algorithm>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <latch>
#include <memory>
#include <mutex>
#include <span>
#include <thread>
#include <vector>

extern "C" forge_rt_status forgeTestReadGuest(forge_rt_instance *, forge_rt_thread_token,
                                              forge_rt_invocation_token, uint64_t, uint64_t, void *,
                                              size_t, forge_rt_memory_fault *) noexcept;

namespace {
    struct TransferGate {
        std::latch copyApproved{1};
        std::latch removalAttempted{1};
    };

    thread_local TransferGate *pausedCopy = nullptr;

    void require(bool passed, const char *expression, int line) {
        if (!passed) {
            std::fprintf(stderr, "runtime_memory.cpp:%d: %s\n", line, expression);
            std::abort();
        }
    }

#define REQUIRE(...) require((__VA_ARGS__), #__VA_ARGS__, __LINE__)

    using Instance = std::unique_ptr<forge_rt_instance, decltype(&forge_rt_destroy)>;

    Instance createInstance() {
        forge_rt_instance *instance = nullptr;
        REQUIRE(forge_rt_create(FORGE_RT_ABI_VERSION, &instance) == FORGE_RT_OK);
        return {instance, forge_rt_destroy};
    }

    forge_rt_thread_token createThread(forge_rt_instance *instance) {
        forge_rt_thread_token token = 0;
        REQUIRE(forge_rt_thread_create(instance, &token) == FORGE_RT_OK);
        return token;
    }

    struct Activation {
        forge_rt_instance *instance;
        forge_rt_thread_token thread;
        forge_rt_invocation_token id = 0;

        forge_rt_status enter(const forge_rt_image &image, const forge_rt_stack *stack = nullptr) {
            return forge_rt_enter(instance, thread, &image, stack, &id);
        }

        forge_rt_status leave() const { return forge_rt_leave(instance, thread, id); }

        forge_rt_status read(uint64_t address, std::span<uint8_t> buffer,
                             forge_rt_memory_fault &fault) const {
            return forge_rt_read_guest(instance, thread, id, address, buffer.size(), buffer.data(),
                                       buffer.size(), &fault);
        }

        forge_rt_status write(uint64_t address, std::span<const uint8_t> buffer,
                              forge_rt_memory_fault &fault) const {
            return forge_rt_write_guest(instance, thread, id, address, buffer.size(), buffer.data(),
                                        buffer.size(), &fault);
        }

        forge_rt_status validate(uint64_t address, uint64_t count, uint32_t access,
                                 forge_rt_memory_fault &fault) const {
            return forge_rt_validate_guest(instance, thread, id, address, count, access, &fault);
        }
    };

    void expectFault(const forge_rt_memory_fault &fault, forge_rt_memory_fault expected) {
        REQUIRE(fault.address == expected.address);
        REQUIRE(fault.access == expected.access);
        REQUIRE(fault.reason == expected.reason);
    }

    constexpr auto readWrite = FORGE_RT_READ | FORGE_RT_WRITE;

    void testSegments() {
        // Two separately owned native allocations abut in the guest address space.
        std::vector<uint8_t> first{10, 11, 12, 13};
        std::vector<uint8_t> second{20, 21, 22};
        const std::array<uint8_t, 2> literal{30, 31};
        std::array<uint8_t, 2> output{40, 41};
        uint64_t firstClaim = 0, secondClaim = 0, outputClaim = 0;
        constexpr uint64_t base = 0x1000;
        const forge_rt_image_region regions[]{
            {base, first.size(), first.data(), readWrite, &firstClaim},
            {base + 4, second.size(), second.data(), readWrite, &secondClaim},
            {base + 7, literal.size(), literal.data(), FORGE_RT_READ | FORGE_RT_EXECUTE, nullptr},
            {base + 10, output.size(), output.data(), FORGE_RT_WRITE, &outputClaim},
        };
        const forge_rt_image image{base, 64, regions, std::size(regions)};
        const auto instance = createInstance();
        Activation active{instance.get(), createThread(instance.get())};
        REQUIRE(forge_rt_register_image(instance.get(), &image) == FORGE_RT_OK);
        REQUIRE(active.enter(image) == FORGE_RT_OK);
        REQUIRE(forge_rt_set_last_error(instance.get(), active.thread, 0xaaff) == FORGE_RT_OK);

        std::array<uint8_t, 4> result{};
        forge_rt_memory_fault fault{17, 18, 19};
        REQUIRE(active.read(base + 2, result, fault) == FORGE_RT_OK);
        REQUIRE(result == std::array<uint8_t, 4>{12, 13, 20, 21});
        expectFault(fault, {17, 18, 19});
        const std::array<uint8_t, 4> input{80, 81, 82, 83};
        REQUIRE(active.write(base + 1, input, fault) == FORGE_RT_OK);
        REQUIRE(first == std::vector<uint8_t>({10, 80, 81, 82}));
        REQUIRE(second == std::vector<uint8_t>({83, 21, 22}));
        REQUIRE(active.read(base + 5, result, fault) == FORGE_RT_OK);
        REQUIRE(result == std::array<uint8_t, 4>{21, 22, 30, 31});
        REQUIRE(active.validate(base + 1, 5, readWrite, fault) == FORGE_RT_OK);

        const auto before = second;
        REQUIRE(active.write(base + 5, input, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 7, FORGE_RT_WRITE, FORGE_RT_FAULT_PERMISSION});
        REQUIRE(second == before);
        REQUIRE(active.validate(base + 5, 4, readWrite, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 7, readWrite, FORGE_RT_FAULT_PERMISSION});

        result.fill(0xcd);
        const auto unchanged = result;
        REQUIRE(active.read(base + 7, result, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 9, FORGE_RT_READ, FORGE_RT_FAULT_UNMAPPED});
        REQUIRE(result == unchanged);
        REQUIRE(active.read(base + 10, result, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 10, FORGE_RT_READ, FORGE_RT_FAULT_PERMISSION});
        REQUIRE(result == unchanged);
        REQUIRE(active.write(base + 10, input, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 12, FORGE_RT_WRITE, FORGE_RT_FAULT_UNMAPPED});
        REQUIRE(output == std::array<uint8_t, 2>{40, 41});

        uint32_t lastError = 0;
        REQUIRE(forge_rt_get_last_error(instance.get(), active.thread, &lastError) == FORGE_RT_OK);
        REQUIRE(lastError == 0xaaff);
        REQUIRE(active.leave() == FORGE_RT_OK);
    }

    constexpr bool catalogueEffects() {
        using namespace forge::win64;
        static_assert(crtStricmp.error().empty() && crtAtoi.error().empty());
        static_assert(crtAtoi.arguments.size() == 1 && !crtAtoi.arguments[0].optional &&
                      crtAtoi.arguments[0].size == 1024 * 1024);
        static_assert(crtStrcmp.returningEffects == ReturningEffects::Unknown);
        static_assert(services[43].nativeSymbol == crtStricmp.nativeSymbol);
        static_assert(services[44].nativeSymbol == getEnvironmentVariableW.nativeSymbol);
        static_assert(services[45].nativeSymbol == crtAtoi.nativeSymbol);
        static_assert(services[46].nativeSymbol == crtStrtol.nativeSymbol);
        static_assert(services[47].nativeSymbol == crtStrtoul.nativeSymbol);
        static_assert(services[48].nativeSymbol == "forge_rt_msvcrt_strchr");
        static_assert(crtStrchr.error().empty() && crtStrchr.dll == "msvcrt.dll" &&
                      crtStrchr.name == "strchr" && crtStrchr.result == Value::Address &&
                      crtStrchr.requirement == Requirement::Instance &&
                      crtStrchr.returningEffects == ReturningEffects::Unknown &&
                      crtStrchr.lastError == LastError::Preserve &&
                      !crtStrchr.returnsProcessStorage);
        static_assert(
            crtStrchr.arguments.size() == 2 && crtStrchr.arguments[1].type == Value::I32 &&
            crtStrchr.arguments[0].access == Access::Input &&
            crtStrchr.arguments[0].extent == Extent::CString &&
            crtStrchr.arguments[0].size == 1024 * 1024 && !crtStrchr.arguments[0].optional);
        static_assert(getEnvironmentVariableW.requirement == Requirement::Process &&
                      getEnvironmentVariableW.lastError == LastError::OnFailure &&
                      getEnvironmentVariableW.result == Value::U32);
        static_assert(!getEnvironmentVariableW.validArgument(
            {Value::Address, Access::Input, Extent::Utf16String, 0}));
        static_assert(!getEnvironmentVariableW.validArgument(
            {Value::Address, Access::Output, Extent::Utf16Capacity, 1, true}));
        static_assert(utf16Bytes(UINT32_MAX) == 8589934590ULL);

        for (const auto &service : services) {
            const bool certified = service.nativeSymbol == crtStricmp.nativeSymbol ||
                                   service.nativeSymbol == crtAtoi.nativeSymbol;
            const auto expected =
                certified ? ReturningEffects::ReadOnlyInputsExceptErrno : ReturningEffects::Unknown;

            if (service.returningEffects != expected) {
                return false;
            }
        }

        return true;
    }

    static_assert(catalogueEffects());

    // Representable in the fixed uint8_t type, deliberately absent from the catalogue.
    constexpr auto invalidEffects = static_cast<forge::win64::ReturningEffects>(255);

    constexpr bool returningEffectContracts() {
        using namespace forge::win64;
        constexpr auto readOnly = withReturningEffects(crtStrcmp, ReturningEffects::ReadOnlyInputs);
        static_assert(readOnly.error().empty());

        constexpr auto rejected = [](ServiceBinding binding, auto member, auto replacement) {
            binding.*member = replacement;
            return !binding.error().empty();
        };

        for (const auto &service : {readOnly, crtStricmp, crtAtoi}) {
            if (!rejected(service, &ServiceBinding::returningEffects, invalidEffects) ||
                !rejected(service, &ServiceBinding::convention, Convention::Variadic) ||
                !rejected(service, &ServiceBinding::control, Control::Terminates) ||
                !rejected(service, &ServiceBinding::callback, Callback::Registration) ||
                !rejected(service, &ServiceBinding::returnsProcessStorage, true) ||
                !rejected(service, &ServiceBinding::lastError, LastError::OnFailure) ||
                !rejected(service, &ServiceBinding::result, Value::Void) ||
                !rejected(service, &ServiceBinding::result, Value::Handle) ||
                !rejected(service, &ServiceBinding::result, Value::Address) ||
                !rejected(service, &ServiceBinding::arguments, getLastError.arguments)) {
                return false;
            }

            const auto first = service.arguments[0];
            const Argument incompatible[]{
                {Value::Address},
                {Value::Address, Access::Output, Extent::Fixed, 4, first.optional},
                {Value::Address, Access::InOut, Extent::Fixed, 4, first.optional},
                {Value::Address, Access::Input, Extent::Fixed, 4, first.optional},
            };

            const auto rejectsPair = [&](Argument second) {
                const auto args = std::array{first, second};
                return rejected(service, &ServiceBinding::arguments, args);
            };

            if (!std::ranges::all_of(incompatible, rejectsPair)) {
                return false;
            }
        }

        for (const auto size : {0u, crtIntegerString.size - 1, crtIntegerString.size + 1}) {
            auto input = crtIntegerString;
            input.size = size;
            const auto args = std::array{input};

            if (!rejected(crtAtoi, &ServiceBinding::arguments, args)) {
                return false;
            }
        }

        for (const auto access : {Access::Input, Access::Output, Access::InOut}) {
            const auto args =
                std::array{Argument{Value::Address, access, Extent::Fixed, crtIntegerString.size}};

            if (!rejected(crtAtoi, &ServiceBinding::arguments, args)) {
                return false;
            }
        }

        constexpr auto exceptErrno = ReturningEffects::ReadOnlyInputsExceptErrno;
        return rejected(crtStrchr, &ServiceBinding::returningEffects,
                        ReturningEffects::ReadOnlyInputs) &&
               rejected(crtStrchr, &ServiceBinding::returningEffects, exceptErrno) &&
               rejected(crtStrtol, &ServiceBinding::returningEffects, exceptErrno) &&
               rejected(crtStrtoul, &ServiceBinding::returningEffects, exceptErrno) &&
               rejected(crtAtoi, &ServiceBinding::requirement, Requirement::Instance) &&
               rejected(crtAtoi, &ServiceBinding::result, Value::U32) &&
               rejected(crtAtoi, &ServiceBinding::arguments,
                        parameters<crtIntegerString, crtIntegerString>) &&
               rejected(crtAtoi, &ServiceBinding::arguments,
                        parameters<crtIntegerString, nullableString>) &&
               rejected(crtAtoi, &ServiceBinding::arguments,
                        parameters<nullableString, crtIntegerString>) &&
               rejected(readOnly, &ServiceBinding::requirement, Requirement::Process) &&
               rejected(crtStricmp, &ServiceBinding::requirement, Requirement::Instance) &&
               rejected(readOnly, &ServiceBinding::arguments, crtStricmp.arguments) &&
               rejected(crtStricmp, &ServiceBinding::arguments, readOnly.arguments);
    }

    static_assert(returningEffectContracts());

    void testBoundedServiceBuffer() {
        using namespace forge::win64;
        constexpr Argument buffer{Value::Address, Access::InOut, Extent::CountArgument, 1};
        constexpr Argument output{Value::Address, Access::Output, Extent::Fixed, 4};
        static_assert(!std::is_constructible_v<GuestBuffer<output>, ServiceInvocation &,
                                               forge::GuestAddress, uint64_t>);
        static constexpr ServiceBinding fixed{"test.dll",         "Fixed",     "testFixed",
                                              parameters<output>, Value::Void, LastError::Preserve};
        static constexpr ServiceBinding binding{
            "test.dll",  "Buffer",           "testBuffer", parameters<buffer, Argument{Value::U32}>,
            Value::Void, LastError::Preserve};
        constexpr auto missingDispatcher = [] {
            auto copy = crtInitterm;
            copy.callback = Callback::None;
            return copy;
        }();
        static_assert(!missingDispatcher.error().empty());
        static_assert(crtOnexit.error().empty() && crtCexit.error().empty() &&
                      crtExit.error().empty());
        static_assert([] {
            auto registration = crtOnexit;
            registration.arguments =
                parameters<Argument{Value::Address, Access::Input, Extent::Fixed, 8}>;
            return !registration.error().empty();
        }());
        static_assert([] {
            auto cleanup = crtCexit;
            cleanup.arguments = fixed.arguments;
            if (cleanup.error().empty()) {
                return false;
            }
            cleanup = crtCexit;
            cleanup.result = Value::Address;
            return !cleanup.error().empty();
        }());
        std::array<uint8_t, 8> bytes{};
        uint64_t claim = 0;
        const forge_rt_image_region row{0x1000, bytes.size(), bytes.data(), readWrite, &claim};
        const forge_rt_image image{row.start, row.size, &row, 1};
        const auto process = createInstance();
        Activation active{process.get(), createThread(process.get())};
        REQUIRE(active.enter(image) == FORGE_RT_OK);
        forge_rt_memory_fault fault{17, 18, 19};
        ServiceInvocation call{active.instance, active.thread, fault};
        REQUIRE(call.resolveCurrent() == FORGE_RT_OK);

        const auto args = std::tuple{row.start, row.start, 3u};
        const auto name = guestBuffer<getEnvironmentVariableW, 0>(call, args);
        uint16_t unit = 17;
        REQUIRE(name.readScalar(65534, unit) == FORGE_RT_INVALID_ARGUMENT && unit == 17);
        const auto wide = guestBuffer<getEnvironmentVariableW, 1>(call, args);
        REQUIRE(wide.writeScalar(4, uint16_t{65}) == FORGE_RT_OK);
        REQUIRE(wide.writeScalar(5, uint16_t{66}) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(bytes[4] == 65 && bytes[5] == 0 && bytes[6] == 0);
        bytes.fill(0);

        const auto view = guestBuffer<binding, 0>(call, std::tuple{row.start, 4u});
        REQUIRE(view.validate() == FORGE_RT_OK);
        const std::array<uint8_t, 4> data{1, 2, 3, 4};
        REQUIRE(view.write(0, data) == FORGE_RT_OK);
        uint32_t value = 0;
        REQUIRE(view.readScalar(0, value) == FORGE_RT_OK && value == 0x04030201);
        // The backing is eight bytes, but this argument lends only the first four.
        REQUIRE(view.writeScalar(1, UINT32_MAX) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(view.readScalar(UINT64_MAX, value) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(value == 0x04030201 && bytes[4] == 0 && bytes[1] == 2);
        const auto fixedView = guestBuffer<fixed, 0>(call, std::tie(row.start));
        REQUIRE(fixedView.writeScalar(4, UINT32_MAX) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(bytes[4] == 0 && bytes[7] == 0);
        expectFault(fault, {17, 18, 19});

        const auto crossing = guestBuffer<binding, 0>(call, std::tuple{row.start + 6, 4u});
        REQUIRE(crossing.write(0, data) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {row.start + 8, FORGE_RT_WRITE, FORGE_RT_FAULT_UNMAPPED});
        REQUIRE(bytes[6] == 0 && bytes[7] == 0);
        const auto nullView = guestBuffer<fixed, 0>(call, std::tuple{uint64_t{0}});
        const auto endView = guestBuffer<fixed, 0>(call, std::tuple{UINT64_MAX});
        REQUIRE(nullView.validate() == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {0, FORGE_RT_WRITE, FORGE_RT_FAULT_UNMAPPED});
        REQUIRE(endView.writeScalar(1, uint8_t{1}) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {UINT64_MAX, FORGE_RT_WRITE, FORGE_RT_FAULT_OVERFLOW});
        REQUIRE(active.leave() == FORGE_RT_OK);
        fault = {17, 18, 19};
        REQUIRE(nullView.validate() == FORGE_RT_INVALID_INVOCATION);
        expectFault(fault, {17, 18, 19});
        REQUIRE(endView.writeScalar(1, uint8_t{1}) == FORGE_RT_INVALID_INVOCATION);
        expectFault(fault, {17, 18, 19});
        REQUIRE(view.readScalar(0, value) == FORGE_RT_INVALID_INVOCATION);
    }

    void testRangeBoundaries() {
        std::array<uint8_t, 2> last{0xc3, 0x81};
        uint64_t claim = 0;
        constexpr uint64_t top = UINT64_MAX;
        const forge_rt_image_region row{top - 1, 2, last.data(), readWrite, &claim};
        const forge_rt_image image{top - 1, 2, &row, 1};
        const auto instance = createInstance();
        Activation active{instance.get(), createThread(instance.get())};
        REQUIRE(forge_rt_register_image(instance.get(), &image) == FORGE_RT_OK);
        REQUIRE(active.enter(image) == FORGE_RT_OK);

        std::array<uint8_t, 1> byte{};
        std::array<uint8_t, 2> both{};
        forge_rt_memory_fault fault{};
        REQUIRE(active.read(top, byte, fault) == FORGE_RT_OK);
        REQUIRE(byte[0] == 0x81);
        REQUIRE(active.read(top - 1, both, fault) == FORGE_RT_OK);
        REQUIRE(both == last);
        REQUIRE(active.write(top, both, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {top, FORGE_RT_WRITE, FORGE_RT_FAULT_OVERFLOW});
        REQUIRE(last == std::array<uint8_t, 2>{0xc3, 0x81});
        REQUIRE(active.read(top, both, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {top, FORGE_RT_READ, FORGE_RT_FAULT_OVERFLOW});
        REQUIRE(both == last);

        REQUIRE(forge_rt_read_guest(active.instance, active.thread, active.id, 0, 0, nullptr, 0,
                                    &fault) == FORGE_RT_OK);
        REQUIRE(forge_rt_write_guest(active.instance, active.thread, active.id, top, 0, nullptr, 0,
                                     &fault) == FORGE_RT_OK);
        REQUIRE(active.validate(top, 0, readWrite, fault) == FORGE_RT_OK);
        fault = {1, 2, 3};
        REQUIRE(forge_rt_read_guest(active.instance, active.thread, active.id, top - 1, 2,
                                    byte.data(), byte.size(), &fault) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_write_guest(active.instance, active.thread, active.id, top, 1, nullptr, 1,
                                     &fault) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(last == both);
        expectFault(fault, {1, 2, 3});
        REQUIRE(active.leave() == FORGE_RT_OK);
        REQUIRE(active.validate(top, 0, readWrite, fault) == FORGE_RT_INVALID_INVOCATION);
        expectFault(fault, {1, 2, 3});
    }

    void checkReusedStack(const Activation &active, const forge_rt_image &image, uint64_t base) {
        forge_rt_memory_fault fault{};
        std::array<uint8_t, 2> result{};
        const std::array<uint8_t, 2> replacement{0x20, 0x48};
        auto next = active;
        REQUIRE(next.enter(image) == FORGE_RT_OK);
        REQUIRE(next.id != active.id);
        REQUIRE(active.read(base, result, fault) == FORGE_RT_INVALID_INVOCATION);
        REQUIRE(next.read(base, result, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base, FORGE_RT_READ, FORGE_RT_FAULT_UNMAPPED});
        REQUIRE(next.leave() == FORGE_RT_OK);

        std::array<uint8_t, 64> freshBytes{}, freshMarks{};
        const forge_rt_stack fresh{base, freshBytes.size(), freshBytes.data(), freshMarks.data(),
                                   base + 48};
        REQUIRE(next.enter(image, &fresh) == FORGE_RT_OK);
        REQUIRE(active.write(base, replacement, fault) == FORGE_RT_INVALID_INVOCATION);
        REQUIRE(next.read(base, result, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base, FORGE_RT_READ, FORGE_RT_FAULT_STACK});
        REQUIRE(next.write(base, replacement, fault) == FORGE_RT_OK);
        REQUIRE(freshBytes[0] == replacement[0] && freshMarks[0] == 0xff);
        REQUIRE(next.leave() == FORGE_RT_OK);
    }

    void testStack() {
        constexpr uint64_t base = 0x70000000;
        std::array<uint8_t, 64> bytes{}, marks{};
        const forge_rt_stack stack{base, bytes.size(), bytes.data(), marks.data(), base + 48};
        const forge_rt_image image{0x1000, 8, nullptr, 0};
        const auto instance = createInstance();
        Activation active{instance.get(), createThread(instance.get())};
        REQUIRE(forge_rt_register_image(instance.get(), &image) == FORGE_RT_OK);
        REQUIRE(active.enter(image, &stack) == FORGE_RT_OK);
        bytes.fill(0x5a);
        marks[1] = 17; // Opaque saved register byte.
        marks[2] = 0xff;
        std::fill_n(marks.begin() + 8, 8, 0xfe);  // Nested guest return.
        std::fill_n(marks.begin() + 48, 8, 0xfe); // Synthetic outer return.

        forge_rt_memory_fault fault{};
        std::array<uint8_t, 2> result{1, 2};
        const std::array<uint8_t, 2> replacement{0x19, 0x47};
        REQUIRE(active.read(base, result, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base, FORGE_RT_READ, FORGE_RT_FAULT_STACK});
        REQUIRE(active.read(base + 1, result, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 1, FORGE_RT_READ, FORGE_RT_FAULT_STACK});
        REQUIRE(result == std::array<uint8_t, 2>{1, 2});
        REQUIRE(active.validate(base + 1, 2, readWrite, fault) == FORGE_RT_GUEST_FAULT);
        REQUIRE(active.write(base, replacement, fault) == FORGE_RT_OK);
        REQUIRE(active.validate(base, 3, readWrite, fault) == FORGE_RT_OK);
        REQUIRE(marks[0] == 0xff && marks[1] == 0xff && marks[2] == 0xff && marks[3] == 0);
        REQUIRE(active.read(base, result, fault) == FORGE_RT_OK);
        REQUIRE(result == replacement);
        REQUIRE(active.read(base + 8, result, fault) == FORGE_RT_OK);
        REQUIRE(result == std::array<uint8_t, 2>{0x5a, 0x5a});
        REQUIRE(active.validate(base + 8, 1, readWrite, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 8, readWrite, FORGE_RT_FAULT_STACK});

        const auto beforeBytes = bytes;
        const auto beforeMarks = marks;
        REQUIRE(active.write(base + 7, replacement, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 8, FORGE_RT_WRITE, FORGE_RT_FAULT_STACK});
        REQUIRE(active.write(base + 47, replacement, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 48, FORGE_RT_WRITE, FORGE_RT_FAULT_STACK});
        REQUIRE(active.read(base + 48, result, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 48, FORGE_RT_READ, FORGE_RT_FAULT_STACK});
        REQUIRE(bytes == beforeBytes && marks == beforeMarks);

        std::thread outsider([&] {
            forge_rt_memory_fault denied{};
            auto copy = replacement;
            REQUIRE(active.read(base, copy, denied) == FORGE_RT_GUEST_FAULT);
            expectFault(denied, {base, FORGE_RT_READ, FORGE_RT_FAULT_STACK});
            REQUIRE(copy == replacement);
        });
        outsider.join();

        Activation inner{instance.get(), createThread(instance.get())};
        REQUIRE(inner.enter(image, &stack) == FORGE_RT_MAPPING_CONFLICT);
        REQUIRE(inner.enter(image) == FORGE_RT_OK);
        REQUIRE(inner.read(base, result, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base, FORGE_RT_READ, FORGE_RT_FAULT_STACK});
        REQUIRE(active.read(base, result, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base, FORGE_RT_READ, FORGE_RT_FAULT_STACK});
        REQUIRE(inner.leave() == FORGE_RT_OK);
        REQUIRE(active.read(base, result, fault) == FORGE_RT_OK);
        REQUIRE(result == replacement);
        REQUIRE(forge_rt_thread_destroy(instance.get(), active.thread) == FORGE_RT_BUSY);
        REQUIRE(active.leave() == FORGE_RT_OK);
        checkReusedStack(active, image, base);
    }

    void testClaims() {
        constexpr uint64_t base = 0x3000;
        std::array<uint8_t, 2> backing{1, 2};
        uint64_t claim = 0;
        const forge_rt_image_region firstRows[]{
            {base, 1, backing.data(), readWrite, &claim},
            {base + 2, 1, backing.data(), FORGE_RT_READ, &claim},
            {base + 3, 1, backing.data() + 1, readWrite, &claim},
        };
        const forge_rt_image first{base, 4, firstRows, std::size(firstRows)};
        // A read-only view of A's mutable bytes still requires their exclusive claim.
        uint8_t fresh = 3;
        uint64_t freshClaim = 0;
        const forge_rt_image_region contenderRows[]{
            {base, 1, &fresh, readWrite, &freshClaim},
            {base + 1, 1, backing.data(), FORGE_RT_READ, &claim},
        };
        const forge_rt_image contender{base, 4, contenderRows, std::size(contenderRows)};
        const forge_rt_image clean{base, 4, contenderRows, 1};
        const auto secondProcess = createInstance();
        forge_rt_memory_fault fault{};

        {
            const auto firstProcess = createInstance();
            REQUIRE(forge_rt_register_image(firstProcess.get(), &first) == FORGE_RT_OK);
            REQUIRE(forge_rt_register_image(firstProcess.get(), &first) == FORGE_RT_OK);
            REQUIRE(forge_rt_register_image(secondProcess.get(), &contender) ==
                    FORGE_RT_MAPPING_CONFLICT);
            REQUIRE(forge_rt_register_image(secondProcess.get(), &clean) == FORGE_RT_OK);
            Activation a{firstProcess.get(), createThread(firstProcess.get())};
            Activation b{secondProcess.get(), createThread(secondProcess.get())};
            REQUIRE(a.enter(first) == FORGE_RT_OK);
            REQUIRE(b.enter(clean) == FORGE_RT_OK);

            std::array<uint8_t, 1> byte{0xab};
            REQUIRE(a.write(base, byte, fault) == FORGE_RT_OK);
            byte[0] = 0;
            REQUIRE(a.read(base + 2, byte, fault) == FORGE_RT_OK && byte[0] == 0xab);
            byte[0] = 0xcd;
            REQUIRE(a.write(base + 2, byte, fault) == FORGE_RT_GUEST_FAULT);
            expectFault(fault, {base + 2, FORGE_RT_WRITE, FORGE_RT_FAULT_PERMISSION});
            REQUIRE(a.read(base, byte, fault) == FORGE_RT_OK && byte[0] == 0xab);
            REQUIRE(b.read(base, byte, fault) == FORGE_RT_OK && byte[0] == 3);
            REQUIRE(forge_rt_detach_image(firstProcess.get(), &first) == FORGE_RT_BUSY);
            REQUIRE(b.leave() == FORGE_RT_OK);
            REQUIRE(a.leave() == FORGE_RT_OK);
            REQUIRE(forge_rt_detach_image(firstProcess.get(), &first) == FORGE_RT_OK);
            REQUIRE(forge_rt_register_image(firstProcess.get(), &first) ==
                    FORGE_RT_MAPPING_CONFLICT);
        }

        REQUIRE(forge_rt_detach_image(secondProcess.get(), &clean) == FORGE_RT_OK);
        const forge_rt_image alias{base, 4, &firstRows[1], 1};
        REQUIRE(forge_rt_register_image(secondProcess.get(), &alias) == FORGE_RT_MAPPING_CONFLICT);
        REQUIRE(backing[0] == 0xab);

        // A sole read-only row claims mutable backing even without any writable row.
        uint8_t cell = 7;
        uint64_t attachedClaim = 0;
        const forge_rt_image_region readOnly{base, 1, &cell, FORGE_RT_READ, &attachedClaim};
        const forge_rt_image_region writable{base, 1, &cell, readWrite, &attachedClaim};
        const forge_rt_image attached{base, 1, &readOnly, 1}, other{base, 1, &writable, 1};
        {
            const auto owner = createInstance();
            REQUIRE(forge_rt_register_image(owner.get(), &attached) == FORGE_RT_OK);
            REQUIRE(forge_rt_register_image(secondProcess.get(), &other) ==
                    FORGE_RT_MAPPING_CONFLICT);
        }

        REQUIRE(forge_rt_register_image(secondProcess.get(), &other) == FORGE_RT_MAPPING_CONFLICT);
    }

    void testSharedImmutableBacking() {
        constexpr uint64_t base = 0x3600;
        const std::array<uint8_t, 2> bytes{9, 27};
        const forge_rt_image_region row{base, bytes.size(), bytes.data(), FORGE_RT_READ, nullptr};
        const forge_rt_image shared{base, bytes.size(), &row, 1};
        const forge_rt_image execution{base + 16, 1, nullptr, 0};
        const auto first = createInstance(), second = createInstance();
        Activation remaining{second.get(), createThread(second.get())};
        REQUIRE(forge_rt_register_image(first.get(), &shared) == FORGE_RT_OK);
        REQUIRE(remaining.enter(shared) == FORGE_RT_OK);
        REQUIRE(forge_rt_detach_image(first.get(), &shared) == FORGE_RT_OK);

        forge_rt_memory_fault fault{};
        std::array<uint8_t, 2> result{};
        Activation detached{first.get(), createThread(first.get())};
        REQUIRE(detached.enter(execution) == FORGE_RT_OK);
        REQUIRE(detached.read(base, result, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base, FORGE_RT_READ, FORGE_RT_FAULT_UNMAPPED});
        REQUIRE(detached.leave() == FORGE_RT_OK);
        REQUIRE(remaining.read(base, result, fault) == FORGE_RT_OK && result == bytes);
        REQUIRE(remaining.leave() == FORGE_RT_OK);
        REQUIRE(forge_rt_detach_image(second.get(), &shared) == FORGE_RT_OK);
    }

    // MEM.G10: compiled guest code depends on executable bytes, so registration refuses every
    // descriptor through which guest routes could write them, and publishes nothing.
    void testExecutableContent() {
        constexpr uint64_t base = 0x3800;
        std::array<uint8_t, 8> code{0xb8, 40, 0, 0, 0, 0xc3, 0xcc, 0xcc};
        std::array<uint8_t, 8> data{};
        uint64_t codeClaim = 0, dataClaim = 0;
        constexpr auto readExecute = FORGE_RT_READ | FORGE_RT_EXECUTE;
        const auto instance = createInstance();
        Activation active{instance.get(), createThread(instance.get())};
        forge_rt_memory_fault fault{};

        // A row may not be both writable and executable.
        const forge_rt_image_region writableCode{base, code.size(), code.data(),
                                                 readWrite | FORGE_RT_EXECUTE, &codeClaim};
        const forge_rt_image mixed{base, 64, &writableCode, 1};
        REQUIRE(forge_rt_register_image(instance.get(), &mixed) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(active.enter(mixed) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(codeClaim == 0);

        // Rows of one descriptor may not lend the same bytes as code and as data.
        const forge_rt_image_region selfAlias[]{
            {base, code.size(), code.data(), readExecute, nullptr},
            {base + 16, 2, code.data() + 6, readWrite, &codeClaim},
        };
        const forge_rt_image aliased{base, 64, selfAlias, std::size(selfAlias)};
        REQUIRE(forge_rt_register_image(instance.get(), &aliased) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(codeClaim == 0);

        const forge_rt_image_region reversedAlias[]{
            {base, 2, code.data() + 6, readWrite, &codeClaim},
            {base + 16, code.size(), code.data(), readExecute, nullptr},
        };
        const forge_rt_image reversed{base, 64, reversedAlias, std::size(reversedAlias)};
        REQUIRE(forge_rt_register_image(instance.get(), &reversed) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(codeClaim == 0);

        // Executable bytes, with natively unrelated writable data beside them in guest space.
        const forge_rt_image_region rows[]{
            {base, code.size(), code.data(), readExecute, nullptr},
            {base + 8, data.size(), data.data(), readWrite, &dataClaim},
        };
        const forge_rt_image image{base, 64, rows, std::size(rows)};
        REQUIRE(forge_rt_register_image(instance.get(), &image) == FORGE_RT_OK);
        REQUIRE(active.enter(image) == FORGE_RT_OK);

        // Guest reads of code succeed. Writes fault before any byte changes.
        std::array<uint8_t, 6> read{};
        REQUIRE(active.read(base, read, fault) == FORGE_RT_OK);
        REQUIRE(std::ranges::equal(read, std::span(code).first(6)));
        const auto before = code;
        const std::array<uint8_t, 2> patch{42, 0};
        REQUIRE(active.write(base + 1, patch, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 1, FORGE_RT_WRITE, FORGE_RT_FAULT_PERMISSION});
        REQUIRE(active.write(base + 7, patch, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 7, FORGE_RT_WRITE, FORGE_RT_FAULT_PERMISSION});
        REQUIRE(code == before);
        REQUIRE(active.write(base + 8, patch, fault) == FORGE_RT_OK);
        REQUIRE(data[0] == 42);

        // A distinct RX view of mutable backing is incompatible even with no writable alias.
        // Both explicit registration and lazy entry reject before claiming, charging or
        // publishing a stack, and leave the caller's output invocation unchanged.
        std::array<uint8_t, 8> candidateCode{0xc3}, candidateData{}, stackBytes{}, stackMarks{};
        uint64_t candidateClaim = 0, candidateDataClaim = 0;
        forge_rt_image_region candidateRows[]{
            {0x8000, 8, candidateData.data(), readWrite, &candidateDataClaim},
            {0x8008, 8, candidateCode.data(), readExecute, &candidateClaim},
        };
        const forge_rt_image candidate{0x8000, 16, candidateRows, std::size(candidateRows)};
        const forge_rt_stack candidateStack{0x71000000, 8, stackBytes.data(), stackMarks.data(),
                                            0x71000000};
        Activation attempt{instance.get(), createThread(instance.get()), 0xabc};
        auto &space = instance->addressSpace;
        const auto allocations = space.allocations().size(), backings = space.backings().size();
        const auto views = space.views().size(), runs = space.pageRuns().size();
        const auto commitment = space.committed(), heldClaim = dataClaim;

        for (const auto initialClaim : {uint64_t{0}, uint64_t{73}}) {
            candidateClaim = initialClaim;
            REQUIRE(forge_rt_register_image(instance.get(), &candidate) ==
                    FORGE_RT_INVALID_ARGUMENT);
            REQUIRE(attempt.enter(candidate, &candidateStack) == FORGE_RT_INVALID_ARGUMENT);
            REQUIRE(attempt.id == 0xabc && candidateClaim == initialClaim &&
                    candidateDataClaim == 0 && dataClaim == heldClaim);
            REQUIRE(space.allocations().size() == allocations &&
                    space.backings().size() == backings && space.views().size() == views &&
                    space.pageRuns().size() == runs && space.committed() == commitment);
            REQUIRE(candidateCode[0] == 0xc3 && code == before);
            REQUIRE(std::ranges::all_of(stackMarks, [](uint8_t mark) { return mark == 0; }));
            REQUIRE(active.read(base, read, fault) == FORGE_RT_OK);
        }

        // Correcting the unregistered descriptor permits lazy registration and execution entry.
        candidateRows[1].claim = nullptr;
        auto aliasedStack = candidateStack;
        aliasedStack.bytes = candidateCode.data();
        REQUIRE(attempt.enter(candidate, &aliasedStack) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(attempt.id == 0xabc && candidateDataClaim == 0 &&
                space.allocations().size() == allocations && space.committed() == commitment);
        REQUIRE(attempt.enter(candidate, &candidateStack) == FORGE_RT_OK);
        REQUIRE(attempt.id != 0xabc && candidateDataClaim != 0 && candidateClaim == 73);
        const forge_rt_image_region stackCode{0xa000, 8, stackBytes.data(), readExecute, nullptr};
        const forge_rt_image stackAlias{0xa000, 8, &stackCode, 1};
        REQUIRE(forge_rt_register_image(instance.get(), &stackAlias) == FORGE_RT_MAPPING_CONFLICT);
        REQUIRE(attempt.leave() == FORGE_RT_OK);
        REQUIRE(forge_rt_detach_image(instance.get(), &candidate) == FORGE_RT_OK);

        // A later image or stack may not lend those bytes writably, wholly or in part.
        uint64_t aliasClaim = 0;
        for (const auto &[offset, size] :
             {std::pair{size_t{0}, code.size()}, std::pair{size_t{5}, size_t{2}},
              std::pair{size_t{7}, size_t{1}}}) {
            const forge_rt_image_region alias{0x5000, size, code.data() + offset, readWrite,
                                              &aliasClaim};
            const forge_rt_image overlay{0x5000, 64, &alias, 1};
            REQUIRE(forge_rt_register_image(instance.get(), &overlay) == FORGE_RT_MAPPING_CONFLICT);
            REQUIRE(aliasClaim == 0);
        }

        std::array<uint8_t, 8> marks{};
        const forge_rt_stack stack{0x70000000, code.size(), code.data(), marks.data(), 0x70000000};
        const forge_rt_image execution{0x6000, 8, nullptr, 0};
        Activation other{instance.get(), createThread(instance.get()), 0xff};
        REQUIRE(other.enter(execution, &stack) == FORGE_RT_MAPPING_CONFLICT);
        REQUIRE(other.id == 0xff);

        // Writable bytes already lent may not become executable through another image.
        for (const auto &[offset, size] :
             {std::pair{size_t{0}, data.size()}, std::pair{size_t{5}, size_t{2}},
              std::pair{size_t{7}, size_t{1}}}) {
            const forge_rt_image_region overlay{0x5000, size, data.data() + offset, readExecute,
                                                nullptr};
            const forge_rt_image remapped{0x5000, 64, &overlay, 1};
            REQUIRE(forge_rt_register_image(instance.get(), &remapped) ==
                    FORGE_RT_MAPPING_CONFLICT);
        }
        REQUIRE(code == before);

        REQUIRE(active.leave() == FORGE_RT_OK);
        REQUIRE(forge_rt_detach_image(instance.get(), &image) == FORGE_RT_OK);
    }

    void testReservations() {
        const uint8_t byte = 8;
        constexpr uint64_t base = 0x4000;
        const forge_rt_image reserved{base, 16, nullptr, 0};
        const forge_rt_image_region row{base + 3, 1, &byte, FORGE_RT_READ, nullptr};
        const forge_rt_image hole{base + 3, 1, &row, 1};
        const forge_rt_image outside{base + 4, 1, &row, 1};
        const forge_rt_image overflowing{UINT64_MAX, 2, nullptr, 0};
        const forge_rt_image_region repeated[]{row, row};
        const forge_rt_image overlap{base, 16, repeated, std::size(repeated)};
        uint8_t mutableByte = 8;
        const forge_rt_image_region unclaimed{base, 1, &mutableByte, readWrite, nullptr};
        const forge_rt_image missingClaim{base, 1, &unclaimed, 1};
        const auto process = createInstance();
        REQUIRE(forge_rt_register_image(process.get(), &missingClaim) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_register_image(process.get(), &overflowing) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_register_image(process.get(), &outside) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_register_image(process.get(), &overlap) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_register_image(process.get(), &reserved) == FORGE_RT_OK);
        REQUIRE(forge_rt_register_image(process.get(), &hole) == FORGE_RT_MAPPING_CONFLICT);
        REQUIRE(forge_rt_detach_image(process.get(), &reserved) == FORGE_RT_OK);
        REQUIRE(forge_rt_register_image(process.get(), &hole) == FORGE_RT_OK);
    }

    void testCompetingClaims() {
        constexpr uint64_t base = 0x3500;
        std::array<uint8_t, 3> bytes{};
        uint64_t firstClaim = 0, sharedClaim = 0, secondClaim = 0;
        const forge_rt_image_region left[]{
            {base, 1, bytes.data(), readWrite, &firstClaim},
            {base + 1, 1, bytes.data() + 1, readWrite, &sharedClaim},
        };
        const forge_rt_image_region right[]{
            {base, 1, bytes.data() + 2, readWrite, &secondClaim},
            {base + 1, 1, bytes.data() + 1, readWrite, &sharedClaim},
        };
        const forge_rt_image first{base, 2, left, 2}, second{base, 2, right, 2};
        const forge_rt_image leftOnly{base, 1, left, 1}, rightOnly{base, 1, right, 1};
        const auto a = createInstance(), b = createInstance();
        forge_rt_status firstStatus = FORGE_RT_INTERNAL_ERROR;
        std::latch commit(2);
        std::thread contender([&] {
            commit.arrive_and_wait();
            firstStatus = forge_rt_register_image(a.get(), &first);
        });
        commit.arrive_and_wait();
        const auto secondStatus = forge_rt_register_image(b.get(), &second);
        contender.join();

        if (firstStatus == FORGE_RT_OK) {
            REQUIRE(secondStatus == FORGE_RT_MAPPING_CONFLICT);
            REQUIRE(forge_rt_register_image(b.get(), &rightOnly) == FORGE_RT_OK);
        } else {
            REQUIRE(firstStatus == FORGE_RT_MAPPING_CONFLICT);
            REQUIRE(secondStatus == FORGE_RT_OK);
            REQUIRE(forge_rt_register_image(a.get(), &leftOnly) == FORGE_RT_OK);
        }
    }

    void testEntryRollback() {
        constexpr uint64_t base = 0x4400;
        std::array<uint8_t, 32> bytes{}, marks{};
        uint8_t cell = 42;
        uint64_t claim = 0;
        const forge_rt_image_region row{base, 1, &cell, readWrite, &claim};
        const forge_rt_image image{base, 32, &row, 1};
        const auto replacement = image;
        const forge_rt_stack colliding{base + 8, bytes.size(), bytes.data(), marks.data(),
                                       base + 8};
        const auto process = createInstance();
        Activation active{process.get(), createThread(process.get()), 0xff};
        REQUIRE(active.enter(image, &colliding) == FORGE_RT_MAPPING_CONFLICT);
        REQUIRE(active.id == 0xff);
        REQUIRE(active.enter(replacement) == FORGE_RT_OK);
        REQUIRE(active.leave() == FORGE_RT_OK);
    }

    void testStackAndImageSegments() {
        constexpr uint64_t base = 0x6000;
        std::array<uint8_t, 2> imageBytes{10, 11};
        std::array<uint8_t, 16> bytes{}, marks{};
        uint64_t claim = 0;
        const forge_rt_image_region region{base, 2, imageBytes.data(), readWrite, &claim};
        const forge_rt_image image{base, 2, &region, 1};
        const forge_rt_stack stack{base + 2, bytes.size(), bytes.data(), marks.data(), base + 10};
        const auto process = createInstance();
        Activation active{process.get(), createThread(process.get())};
        REQUIRE(forge_rt_register_image(process.get(), &image) == FORGE_RT_OK);
        REQUIRE(active.enter(image, &stack) == FORGE_RT_OK);

        forge_rt_memory_fault fault{};
        std::array<uint8_t, 4> result{0xdd, 0xdd, 0xdd, 0xdd};
        const auto sentinel = result;
        REQUIRE(active.read(base, result, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 2, FORGE_RT_READ, FORGE_RT_FAULT_STACK});
        REQUIRE(result == sentinel);
        const std::array<uint8_t, 4> input{5, 6, 7, 8};
        marks[1] = 0xfe;
        REQUIRE(active.write(base, input, fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 3, FORGE_RT_WRITE, FORGE_RT_FAULT_STACK});
        REQUIRE(imageBytes == std::array<uint8_t, 2>{10, 11});
        REQUIRE(bytes[0] == 0 && bytes[1] == 0 && marks[0] == 0 && marks[1] == 0xfe);

        marks[1] = 0;
        REQUIRE(active.write(base, input, fault) == FORGE_RT_OK);
        REQUIRE(imageBytes == std::array<uint8_t, 2>{5, 6});
        REQUIRE(bytes[0] == 7 && bytes[1] == 8 && marks[0] == 0xff && marks[1] == 0xff);
        REQUIRE(active.read(base, result, fault) == FORGE_RT_OK);
        REQUIRE(result == input);
        REQUIRE(active.leave() == FORGE_RT_OK);
    }

    void testConcurrentEntries() {
        constexpr uint64_t base = 0x18000;
        std::array<uint8_t, 4> bytes{};
        uint64_t claim = 0;
        const forge_rt_image_region row{base, bytes.size(), bytes.data(), readWrite, &claim};
        const forge_rt_image image{base, bytes.size(), &row, 1};
        const auto process = createInstance();
        std::latch ready(bytes.size()), entered(bytes.size());
        std::vector<std::thread> threads;
        threads.reserve(bytes.size());

        auto run = [&](unsigned i, forge_rt_thread_token token) {
            Activation active{process.get(), token};
            ready.arrive_and_wait();
            REQUIRE(active.enter(image) == FORGE_RT_OK);
            entered.arrive_and_wait();
            forge_rt_memory_fault fault{};
            std::array<uint8_t, 1> byte{};

            for (unsigned value = 0; value < 32; ++value) {
                const auto expected = static_cast<uint8_t>(32 * i + value);
                byte[0] = expected;
                REQUIRE(active.write(base + i, byte, fault) == FORGE_RT_OK);
                byte[0] = 0;
                REQUIRE(active.read(base + i, byte, fault) == FORGE_RT_OK);
                REQUIRE(byte[0] == expected);
            }

            REQUIRE(active.leave() == FORGE_RT_OK);
        };

        for (unsigned i = 0; i < bytes.size(); ++i) {
            threads.emplace_back(run, i, createThread(process.get()));
        }

        for (auto &thread : threads) {
            thread.join();
        }

        REQUIRE(bytes == std::array<uint8_t, 4>{31, 63, 95, 127});
    }

    // The backing records of these two buffers and the views inside the image's extent.
    std::ptrdiff_t lentRecords(forge_rt_instance &process, const forge_rt_image &image,
                               const uint8_t *first, const uint8_t *second) {
        const std::lock_guard lock(process.mutex);
        const auto &space = process.addressSpace;
        const auto described = [&](const forge::runtime::Backing &backing) {
            return backing.bytes == first || backing.bytes == second;
        };
        const auto inside = [&](const forge::runtime::View &view) {
            return view.start - image.base < image.size;
        };
        return std::ranges::count_if(space.backings(), described) +
               std::ranges::count_if(space.views(), inside);
    }

    void raceDetach(forge_rt_instance *process, const forge_rt_image &execution, bool forced) {
        constexpr uint64_t base = 0x800000;
        constexpr size_t width = 65536;
        auto first = std::make_unique<uint8_t[]>(width);
        auto second = std::make_unique<uint8_t[]>(width);
        std::fill_n(first.get(), width, 0x27);
        std::fill_n(second.get(), width, 0xb1);
        const forge_rt_image_region rows[]{
            {base, width, first.get(), FORGE_RT_READ, nullptr},
            {base + width, width, second.get(), FORGE_RT_READ, nullptr},
        };
        const forge_rt_image image{base, 2 * width, rows, std::size(rows)};
        REQUIRE(forge_rt_register_image(process, &image) == FORGE_RT_OK);
        const auto lent = [&] { return lentRecords(*process, image, first.get(), second.get()); };
        REQUIRE(lent() == 4);
        Activation reader{process, createThread(process)};
        std::latch race(2), retired(1);
        TransferGate gate;

        std::thread read([&] {
            REQUIRE(reader.enter(execution) == FORGE_RT_OK);
            std::vector<uint8_t> out(2 * width, 0x43);
            forge_rt_memory_fault fault{};
            REQUIRE(reader.read(base, out, fault) == FORGE_RT_OK);
            const auto expected = out;
            REQUIRE(std::all_of(expected.begin(), expected.begin() + width,
                                [](uint8_t byte) { return byte == 0x27; }));
            REQUIRE(std::all_of(expected.begin() + width, expected.end(),
                                [](uint8_t byte) { return byte == 0xb1; }));
            std::fill(out.begin(), out.end(), 0x43);
            const auto sentinel = out;
            race.arrive_and_wait();
            pausedCopy = &gate;
            const auto status = forced
                                    ? forgeTestReadGuest(process, reader.thread, reader.id, base,
                                                         out.size(), out.data(), out.size(), &fault)
                                    : reader.read(base, out, fault);

            pausedCopy = nullptr;

            if (forced) {
                REQUIRE(status == FORGE_RT_OK);
            }

            if (status == FORGE_RT_OK) {
                REQUIRE(out == expected);
            } else {
                REQUIRE(status == FORGE_RT_GUEST_FAULT);
                expectFault(fault, {base, FORGE_RT_READ, FORGE_RT_FAULT_UNMAPPED});
                REQUIRE(out == sentinel);
            }

            retired.wait();
            const auto before = out;
            REQUIRE(reader.read(base, out, fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(out == before);
            REQUIRE(reader.leave() == FORGE_RT_OK);
        });

        race.arrive_and_wait();

        if (forced) {
            // The reader has validated both rows and is paused at the transfer. Prove
            // it still holds this process's mapping lock before racing actual removal.
            gate.copyApproved.wait();
            const std::unique_lock check(process->mutex, std::try_to_lock);
            REQUIRE(!check.owns_lock());
            gate.removalAttempted.count_down();
        }

        // Detach retires every record of the buffers before the host releases them.
        REQUIRE(forge_rt_detach_image(process, &image) == FORGE_RT_OK);
        REQUIRE(lent() == 0);
        first.reset();
        second.reset();
        retired.count_down();
        read.join();
        REQUIRE(forge_rt_thread_destroy(process, reader.thread) == FORGE_RT_OK);
    }

    void testMsvcrtBytes() {
        constexpr uint64_t base = 0x1000;
        const std::array<uint8_t, 4> left{0x80, 2, 3, 0}, right{0x80, 2, 7, 0};
        std::array<uint8_t, 4> output{1, 2, 3, 4};
        uint64_t claim = 0;
        const forge_rt_image_region rows[]{
            {base, left.size(), left.data(), FORGE_RT_READ, nullptr},
            {base + 8, 2, left.data(), FORGE_RT_READ, nullptr},
            {base + 10, 2, right.data() + 2, FORGE_RT_READ, nullptr},
            {base + 16, 2, output.data(), readWrite, &claim},
            {base + 18, 2, output.data() + 2, readWrite, &claim},
        };
        const forge_rt_image image{base, 32, rows, std::size(rows)};
        auto instance = createInstance();
        Activation active{instance.get(), createThread(instance.get())};
        REQUIRE(forge_rt_register_image(instance.get(), &image) == FORGE_RT_OK);
        REQUIRE(active.enter(image) == FORGE_RT_OK);
        auto *rt = instance.get();
        auto thread = active.thread;
        REQUIRE(forge_rt_set_last_error(rt, thread, 42) == FORGE_RT_OK);

        uint64_t word = 987;
        int32_t order = 0;
        forge_rt_memory_fault fault{1, 2, 3};
        for (const auto address : {base, uint64_t{0}}) {
            REQUIRE(forge_rt_msvcrt_stricmp(rt, thread, address, base, &order, &fault) ==
                    FORGE_RT_INVALID_STATE);
            uint32_t value = 42;
            REQUIRE(forge_rt_msvcrt_atoi(rt, thread, address, &order, &fault) ==
                    FORGE_RT_INVALID_STATE);
            REQUIRE(forge_rt_msvcrt_strtol(rt, thread, address, base, 10, &order, &fault) ==
                    FORGE_RT_INVALID_STATE);
            REQUIRE(forge_rt_msvcrt_strtoul(rt, thread, address, base, 1, &value, &fault) ==
                        FORGE_RT_INVALID_STATE &&
                    value == 42);
            REQUIRE(order == 0);
            expectFault(fault, {1, 2, 3});
        }

        REQUIRE(forge_rt_msvcrt_strlen(rt, thread, base, &word, &fault) == FORGE_RT_OK);
        REQUIRE(word == 3);
        REQUIRE(forge_rt_msvcrt_strcmp(rt, thread, base, base + 8, &order, &fault) == FORGE_RT_OK);
        REQUIRE(order == -1);
        REQUIRE(forge_rt_msvcrt_strcmp(rt, thread, base, base + 1, &order, &fault) == FORGE_RT_OK);
        REQUIRE(order == 1);
        REQUIRE(forge_rt_msvcrt_strcmp(rt, thread, base, base, &order, &fault) == FORGE_RT_OK);
        REQUIRE(order == 0);
        REQUIRE(forge_rt_msvcrt_strncmp(rt, thread, base, base + 8, 3, &order, &fault) ==
                FORGE_RT_OK);
        REQUIRE(order == -1);
        REQUIRE(forge_rt_msvcrt_strncmp(rt, thread, base + 8, base, 3, &order, &fault) ==
                FORGE_RT_OK);
        REQUIRE(order == 1);
        REQUIRE(forge_rt_msvcrt_strncmp(rt, thread, base, base + 8, 2, &order, &fault) ==
                FORGE_RT_OK);
        REQUIRE(order == 0);
        REQUIRE(forge_rt_msvcrt_strncmp(rt, thread, base, base, UINT64_MAX, &order, &fault) ==
                FORGE_RT_OK);
        REQUIRE(order == 0);
        order = 987;
        REQUIRE(forge_rt_msvcrt_strncmp(rt, thread, 0, 0, 0, &order, &fault) == FORGE_RT_OK);
        REQUIRE(order == 0);
        REQUIRE(forge_rt_msvcrt_memcpy(rt, thread, base + 16, base + 8, 4, &word, &fault) ==
                FORGE_RT_OK);
        REQUIRE(word == base + 16 && output == right);
        expectFault(fault, {1, 2, 3});

        word = 987;
        order = 987;
        REQUIRE(forge_rt_msvcrt_strcmp(rt, thread, base + 4, 0, &order, &fault) ==
                FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 4, FORGE_RT_READ, FORGE_RT_FAULT_UNMAPPED});
        REQUIRE(order == 987);
        REQUIRE(forge_rt_msvcrt_memcpy(rt, thread, base + 17, base, 4, &word, &fault) ==
                FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 20, FORGE_RT_WRITE, FORGE_RT_FAULT_UNMAPPED});
        REQUIRE(word == 987 && output == right);
        REQUIRE(forge_rt_msvcrt_memcpy(rt, thread, base + 16, base + 2, 4, &word, &fault) ==
                FORGE_RT_GUEST_FAULT);
        expectFault(fault, {base + 4, FORGE_RT_READ, FORGE_RT_FAULT_UNMAPPED});
        REQUIRE(word == 987 && output == right);
        REQUIRE(forge_rt_msvcrt_strlen(rt, thread, 0, &word, &fault) == FORGE_RT_GUEST_FAULT);
        expectFault(fault, {0, FORGE_RT_READ, FORGE_RT_FAULT_UNMAPPED});
        REQUIRE(word == 987);
        REQUIRE(forge_rt_msvcrt_memcpy(rt, thread, base + 17, base + 16, 3, &word, &fault) ==
                FORGE_RT_OK);
        const std::array<uint8_t, 4> overlapped{0x80, 0x80, 2, 7};
        REQUIRE(word == base + 17 && output == overlapped);
        REQUIRE(forge_rt_msvcrt_memcpy(rt, thread, 1, 0, 0, &word, &fault) == FORGE_RT_OK);
        REQUIRE(word == 1 && output == overlapped);

        uint32_t lastError = 0;
        REQUIRE(forge_rt_get_last_error(rt, thread, &lastError) == FORGE_RT_OK && lastError == 42);
        REQUIRE(active.leave() == FORGE_RT_OK);
    }

    void testStringService() {
        constexpr uint64_t base = 0x1000;
        std::array<uint8_t, 3> first{'a', 0x80, 'c'};
        std::array<uint8_t, 3> second{'d', 0, 0};
        uint64_t claim = 0;
        const forge_rt_image_region rows[]{
            {base, first.size(), first.data(), FORGE_RT_READ, nullptr},
            {base + first.size(), second.size(), second.data(), readWrite, &claim}};
        const forge_rt_image image{base, 64, rows, std::size(rows)};
        const auto instance = createInstance();
        Activation active{instance.get(), createThread(instance.get())};
        forge_rt_memory_fault fault{17, 18, 19};
        int32_t length = -99;
        auto call = [&](uint64_t address) {
            return forge_rt_lstrlen_a(instance.get(), active.thread, address, &length, &fault);
        };

        REQUIRE(call(0) == FORGE_RT_INVALID_INVOCATION && length == -99);
        REQUIRE(active.enter(image) == FORGE_RT_OK);
        REQUIRE(forge_rt_set_last_error(instance.get(), active.thread, 0xfedcba98) == FORGE_RT_OK);
        REQUIRE(call(base) == FORGE_RT_OK && length == 4);
        REQUIRE(first == (std::array<uint8_t, 3>{'a', 0x80, 'c'}));
        REQUIRE(second == (std::array<uint8_t, 3>{'d', 0, 0}));
        expectFault(fault, {17, 18, 19});
        REQUIRE(call(base + 4) == FORGE_RT_OK && length == 0);
        REQUIRE(call(0) == FORGE_RT_OK && length == 0);
        second[1] = 'e';
        REQUIRE(call(base) == FORGE_RT_OK && length == 5);
        second[2] = 'f';
        REQUIRE(call(base) == FORGE_RT_GUEST_FAULT && length == 5);
        expectFault(fault, {base + 6, FORGE_RT_READ, FORGE_RT_FAULT_UNMAPPED});
        REQUIRE(call(base + 32) == FORGE_RT_GUEST_FAULT && length == 5);
        REQUIRE(forge_rt_lstrlen_a(instance.get(), active.thread, base, nullptr, &fault) ==
                FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_lstrlen_a(instance.get(), active.thread, base, &length, nullptr) ==
                FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_lstrlen_a(nullptr, active.thread, base, &length, &fault) ==
                FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_lstrlen_a(instance.get(), 0, base, &length, &fault) ==
                FORGE_RT_INVALID_THREAD);
        uint32_t last = 0;
        REQUIRE(forge_rt_get_last_error(instance.get(), active.thread, &last) == FORGE_RT_OK);
        REQUIRE(last == 0xfedcba98);
        REQUIRE(active.leave() == FORGE_RT_OK);
        REQUIRE(call(base) == FORGE_RT_INVALID_INVOCATION && length == 5);
        REQUIRE(forge_rt_thread_destroy(instance.get(), active.thread) == FORGE_RT_OK);
        REQUIRE(call(base) == FORGE_RT_INVALID_THREAD && length == 5);
    }

    void testByteSearch() {
        constexpr uint64_t page = 0x140002000, start = page - 3;
        constexpr std::array<uint8_t, 3> first{'a', 0x80, 'a'};
        constexpr std::array<uint8_t, 5> second{0xff, 0, 'b', 'c', 'd'};
        uint8_t denied = 'z';
        uint64_t claim = 0;
        const auto end = page + second.size();
        const forge_rt_image_region rows[]{
            {start, first.size(), first.data(), FORGE_RT_READ, nullptr},
            {page, second.size(), second.data(), FORGE_RT_READ, nullptr},
            {end, 1, &denied, FORGE_RT_WRITE, &claim},
        };
        const forge_rt_image image{start, end + 1 - start, rows, std::size(rows)};
        const auto owner = createInstance();
        Activation active{owner.get(), createThread(owner.get())};
        REQUIRE(active.enter(image) == FORGE_RT_OK);
        REQUIRE(forge_rt_set_last_error(owner.get(), active.thread, 77) == FORGE_RT_OK);
        forge_rt_memory_fault fault{11, 12, 13};
        uint64_t result = 31;
        const auto search = [&](uint64_t input, int32_t ch) {
            return forge_rt_msvcrt_strchr(owner.get(), active.thread, input, ch, &result, &fault);
        };

        REQUIRE(search(start, 'a') == FORGE_RT_OK && result == start);
        REQUIRE(search(start, 'A') == FORGE_RT_OK && result == 0);
        REQUIRE(search(start, 'b') == FORGE_RT_OK && result == 0);
        REQUIRE(search(start, -128) == FORGE_RT_OK && result == start + 1);
        REQUIRE(search(start, 0x180) == FORGE_RT_OK && result == start + 1);
        REQUIRE(search(start, -1) == FORGE_RT_OK && result == page);
        REQUIRE(search(start, 0x100) == FORGE_RT_OK && result == page + 1);
        REQUIRE(search(page + 1, 0) == FORGE_RT_OK && result == page + 1);
        REQUIRE(search(page + 1, 'b') == FORGE_RT_OK && result == 0);
        REQUIRE(search(page + 2, 'd') == FORGE_RT_OK && result == end - 1);
        REQUIRE(forge_rt_msvcrt_strchr(owner.get(), active.thread, start, 0, nullptr, &fault) ==
                FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_msvcrt_strchr(owner.get(), active.thread, start, 0, &result, nullptr) ==
                FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_msvcrt_strchr(owner.get(), 0, start, 0, &result, &fault) ==
                FORGE_RT_INVALID_THREAD);
        expectFault(fault, {11, 12, 13});

        REQUIRE(search(page + 2, 'z') == FORGE_RT_GUEST_FAULT && result == end - 1);
        expectFault(fault, {end, FORGE_RT_READ, FORGE_RT_FAULT_PERMISSION});
        REQUIRE(search(end + 1, 0) == FORGE_RT_GUEST_FAULT && result == end - 1);
        expectFault(fault, {end + 1, FORGE_RT_READ, FORGE_RT_FAULT_UNMAPPED});
        REQUIRE(search(0, 0) == FORGE_RT_GUEST_FAULT && result == end - 1);
        expectFault(fault, {0, FORGE_RT_READ, FORGE_RT_FAULT_UNMAPPED});
        uint32_t last = 0;
        REQUIRE(forge_rt_get_last_error(owner.get(), active.thread, &last) == FORGE_RT_OK);
        REQUIRE(last == 77 && denied == 'z');
        REQUIRE(active.leave() == FORGE_RT_OK);
    }

    void testStringLimitAndOverflow() {
        constexpr size_t limit = size_t{1024} * 1024;
        std::vector<uint8_t> bytes(limit + 1, 'x');
        uint64_t claim = 0;
        const forge_rt_image_region row{0x1000, bytes.size(), bytes.data(), readWrite, &claim};
        const forge_rt_image image{row.start, row.size, &row, 1};
        const auto instance = createInstance();
        Activation active{instance.get(), createThread(instance.get())};
        REQUIRE(active.enter(image) == FORGE_RT_OK);
        int32_t length = -1;
        forge_rt_memory_fault fault{17, 18, 19};
        bytes[limit] = 0;
        uint64_t match = 987;
        const auto search = [&](uint64_t input, int32_t ch) {
            return forge_rt_msvcrt_strchr(instance.get(), active.thread, input, ch, &match, &fault);
        };

        REQUIRE(search(row.start, 0) == FORGE_RT_RESOURCE_EXHAUSTED && match == 987);
        expectFault(fault, {17, 18, 19});
        bytes[limit - 1] = '!';
        REQUIRE(search(row.start, '!') == FORGE_RT_OK && match == row.start + limit - 1);
        bytes[limit - 1] = 0;
        REQUIRE(search(row.start, 0) == FORGE_RT_OK && match == row.start + limit - 1);
        bytes[limit - 1] = 'x';

        REQUIRE(forge_rt_lstrlen_a(instance.get(), active.thread, row.start, &length, &fault) ==
                FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(length == -1);
        expectFault(fault, {17, 18, 19});

        for (const size_t end : {size_t{255}, size_t{256}, size_t{257}, limit - 1}) {
            bytes[end] = 0;
            REQUIRE(forge_rt_lstrlen_a(instance.get(), active.thread, row.start, &length, &fault) ==
                    FORGE_RT_OK);
            REQUIRE(length == static_cast<int32_t>(end));
            bytes[end] = 'x';
        }

        REQUIRE(active.leave() == FORGE_RT_OK);
        REQUIRE(forge_rt_detach_image(instance.get(), &image) == FORGE_RT_OK);
        uint8_t topByte = 0;
        uint64_t topClaim = 0;
        const forge_rt_image_region top{UINT64_MAX, 1, &topByte, readWrite, &topClaim};
        const forge_rt_image topImage{UINT64_MAX, 1, &top, 1};
        REQUIRE(active.enter(topImage) == FORGE_RT_OK);
        REQUIRE(search(UINT64_MAX, 0) == FORGE_RT_OK && match == UINT64_MAX);
        REQUIRE(search(UINT64_MAX, 'x') == FORGE_RT_OK && !match);
        REQUIRE(forge_rt_lstrlen_a(instance.get(), active.thread, UINT64_MAX, &length, &fault) ==
                FORGE_RT_OK);
        REQUIRE(length == 0);
        topByte = 'x';
        REQUIRE(search(UINT64_MAX, 'x') == FORGE_RT_OK && match == UINT64_MAX);
        REQUIRE(search(UINT64_MAX, 0) == FORGE_RT_GUEST_FAULT && match == UINT64_MAX);
        expectFault(fault, {UINT64_MAX, FORGE_RT_READ, FORGE_RT_FAULT_OVERFLOW});
        REQUIRE(forge_rt_lstrlen_a(instance.get(), active.thread, UINT64_MAX, &length, &fault) ==
                FORGE_RT_GUEST_FAULT);
        REQUIRE(length == 0);
        expectFault(fault, {UINT64_MAX, FORGE_RT_READ, FORGE_RT_FAULT_OVERFLOW});
        REQUIRE(active.leave() == FORGE_RT_OK);
        REQUIRE(forge_rt_detach_image(instance.get(), &topImage) == FORGE_RT_OK);
    }

    void testStringStackAndPermissions() {
        constexpr uint64_t base = 0x70000000;
        std::array<uint8_t, 64> bytes{}, marks{};
        const forge_rt_stack stack{base, bytes.size(), bytes.data(), marks.data(), base + 48};
        uint8_t denied = 0;
        uint64_t claim = 0;
        const forge_rt_image_region row{0x1000, 1, &denied, FORGE_RT_WRITE, &claim};
        const forge_rt_image image{row.start, row.size, &row, 1};
        const auto instance = createInstance();
        Activation active{instance.get(), createThread(instance.get())};
        REQUIRE(active.enter(image, &stack) == FORGE_RT_OK);
        int32_t length = 42;
        forge_rt_memory_fault fault{};
        auto call = [&](uint64_t address) {
            return forge_rt_lstrlen_a(instance.get(), active.thread, address, &length, &fault);
        };
        REQUIRE(call(row.start) == FORGE_RT_GUEST_FAULT && length == 42);
        expectFault(fault, {row.start, FORGE_RT_READ, FORGE_RT_FAULT_PERMISSION});
        for (uint8_t mark : {uint8_t{0}, uint8_t{17}}) {
            marks[0] = mark;
            REQUIRE(call(base) == FORGE_RT_GUEST_FAULT && length == 42);
            expectFault(fault, {base, FORGE_RT_READ, FORGE_RT_FAULT_STACK});
        }

        marks[0] = FORGE_RT_MARK_CONCRETE;
        REQUIRE(call(base) == FORGE_RT_OK && length == 0);
        bytes[0] = 'a';
        REQUIRE(call(base) == FORGE_RT_GUEST_FAULT && length == 0);
        expectFault(fault, {base + 1, FORGE_RT_READ, FORGE_RT_FAULT_STACK});
        marks[1] = FORGE_RT_MARK_CONCRETE;
        REQUIRE(call(base) == FORGE_RT_OK && length == 1);
        // Function-level hosts retain the existing opaque-save semantics for this byte.
        marks[2] = FORGE_RT_MARK_CALLBACK_RETURN;
        REQUIRE(call(base) == FORGE_RT_OK && length == 1);
        bytes[1] = 'b';
        REQUIRE(call(base) == FORGE_RT_GUEST_FAULT && length == 1);
        expectFault(fault, {base + 2, FORGE_RT_READ, FORGE_RT_FAULT_STACK});
        const std::array<uint8_t, 2> replacement{0, 0};
        REQUIRE(active.write(base + 1, replacement, fault) == FORGE_RT_OK);
        REQUIRE(bytes[1] == 0 && marks[2] == FORGE_RT_MARK_CONCRETE);
        REQUIRE(call(stack.outerReturn) == FORGE_RT_GUEST_FAULT && length == 1);
        expectFault(fault, {stack.outerReturn, FORGE_RT_READ, FORGE_RT_FAULT_STACK});
        std::thread foreign(
            [&] { REQUIRE(call(base) == FORGE_RT_INVALID_INVOCATION && length == 1); });
        foreign.join();
        REQUIRE(active.leave() == FORGE_RT_OK);
    }

    void testConcurrentDetach() {
        const forge_rt_image execution{0x1000, 16, nullptr, 0};
        const auto process = createInstance();
        REQUIRE(forge_rt_register_image(process.get(), &execution) == FORGE_RT_OK);

        for (unsigned trial = 0; trial < 32; ++trial) {
            raceDetach(process.get(), execution, trial == 0);
        }
    }
} // namespace

// Linked only to the instrumented translation unit that runs the first removal trial.
void forgeMemoryTransferProbe() noexcept {
    REQUIRE(pausedCopy != nullptr);
    pausedCopy->copyApproved.count_down();
    pausedCopy->removalAttempted.wait();
}

void testRuntimeMemory() {
    testMsvcrtBytes();
    testByteSearch();
    testBoundedServiceBuffer();
    testStringService();
    testStringLimitAndOverflow();
    testStringStackAndPermissions();
    testSegments();
    testRangeBoundaries();
    testStack();
    testStackAndImageSegments();
    testClaims();
    testSharedImmutableBacking();
    testExecutableContent();
    testCompetingClaims();
    testReservations();
    testEntryRollback();
    testConcurrentEntries();
    testConcurrentDetach();
}
