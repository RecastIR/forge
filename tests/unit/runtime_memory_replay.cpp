#include "runtime_memory_replay.h"

#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/instance.h"
#include "../support/address_space_test_access.h"
#include "../support/native_injection.h"
#include <forge/msvcrt_process.h>
#include <forge/process.h>
#include <forge/runtime.h>

#include <algorithm>
#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <mutex>
#include <set>

namespace forge::test {
    namespace {
        using namespace forge::runtime;
        using Kind = TraceOutcome::Kind;

        constexpr uint64_t highestUser = 0x7ffffffeffff;

        // Values the harness stores before every call. A call may change one only where its
        // contract says so, which the replay checks after each call.
        constexpr forge_rt_memory_fault faultSentinel{0xfa017fa017fa017f, 0xa5a5a5a5, 0x5a5a5a5a};
        constexpr int32_t flagSentinel = -1;
        constexpr uint64_t valueSentinel = UINT64_MAX;
        constexpr uint8_t readSentinel = 0xa5;
        constexpr uint32_t errorSentinel = 0x5e7e1a57;
        constexpr int32_t errnoSentinel = 0x5e7e;
        constexpr int32_t crtEnomem = 12;
        // The execution result kind before any terminal result is recorded.
        constexpr uint32_t pendingKind = 0;

        // The observation of a production outcome: absolute fault address, error or value.
        TraceOutcome absolute(Kind kind, uint64_t address = 0, uint32_t number = 0,
                              uint32_t access = 0) {
            return {kind, {"", static_cast<int64_t>(address)}, number, access};
        }

        bool sameFault(const forge_rt_memory_fault &left, const forge_rt_memory_fault &right) {
            return left.address == right.address && left.access == right.access &&
                   left.reason == right.reason;
        }

        // The access a fault of the operation reports: a write, a read, the requested scalar
        // access, or a store of a query or protection output.
        uint32_t impliedAccess(const TraceOp &op) {
            switch (op.operation) {
            case TraceOperation::Read:
                return FORGE_RT_READ;
            case TraceOperation::Resolve:
                return op.value;
            default:
                return FORGE_RT_WRITE;
            }
        }

        std::optional<ModelKind> modelKind(AllocationKind kind) {
            switch (kind) {
            case AllocationKind::ManagedImage:
                return ModelKind::Image;
            case AllocationKind::ProcessParameters:
                return ModelKind::Parameters;
            case AllocationKind::CrtStreamStorage:
                return ModelKind::Streams;
            case AllocationKind::ImportAddresses:
                return ModelKind::Imports;
            case AllocationKind::ActiveStack:
                return ModelKind::Stack;
            case AllocationKind::HeapBlock:
                return ModelKind::Heap;
            case AllocationKind::PrivateReservation:
                return ModelKind::Reservation;
            default:
                return {};
            }
        }

        // The first line on which two descriptions differ, with both versions.
        std::string firstDifference(const std::string &model, const std::string &runtime) {
            size_t at = 0;

            while (at < model.size() && at < runtime.size() && model[at] == runtime[at]) {
                ++at;
            }

            const auto lineOf = [&](const std::string &text) {
                const auto start = text.rfind('\n', at == 0 ? 0 : at - 1);
                const auto from = start == std::string::npos || at == 0 ? 0 : start + 1;
                const auto end = text.find('\n', from);
                return text.substr(from, end == std::string::npos ? std::string::npos : end - from);
            };

            return "model:   " + lineOf(model) + "\nruntime: " + lineOf(runtime);
        }

        std::string hexText(uint64_t value) {
            char text[32];
            std::snprintf(text, sizeof(text), "0x%" PRIx64, value);
            return text;
        }

        // The artifact a trace declares, at one base, with the storage it borrows.
        struct Artifact {
            std::vector<std::vector<uint8_t>> immutable, initial;
            std::vector<forge_rt_fragment> fragments;
            std::vector<forge_rt_backing> backings;
            std::vector<forge_rt_region_template> rows;
            std::vector<forge_rt_section_protection> sections;
            forge_rt_query_header_artifact header{};

            Artifact(const ModelImage &image, uint64_t base, void (*entry)(forge_rt_execution *)) {
                immutable.reserve(image.templates.size());
                initial.reserve(image.templates.size());
                fragments.reserve(image.templates.size());

                for (const auto &source : image.templates) {
                    if (source.immutable) {
                        immutable.push_back(source.initial);
                        backings.push_back({source.size, immutable.back().data(), nullptr, 0});
                        continue;
                    }

                    initial.push_back(source.initial);
                    fragments.push_back({0, source.size, initial.back().data()});
                    backings.push_back({source.size, nullptr, &fragments.back(), 1});
                }

                for (const auto &row : image.rows) {
                    rows.push_back(
                        {base + row.rva, row.size, row.backing, row.offset, row.permissions});
                }

                for (const auto &section : image.sections) {
                    sections.push_back({section.rva, section.size, section.attributes});
                }

                const forge_rt_artifact descriptor{
                    image.version,   base,        image.size,  0,       0, backings.data(),
                    backings.size(), rows.data(), rows.size(), nullptr, 0, entry};
                header = {{{{{{descriptor, "trace.exe"}, nullptr, 0}, nullptr, 0}, 3},
                           sections.data(),
                           sections.size()},
                          image.sizeOfHeaders};
            }

            Artifact(const Artifact &) = delete;
            Artifact &operator=(const Artifact &) = delete;

            const forge_rt_artifact *descriptor() const {
                return &header.protection.pe.functions.crt.named.artifact;
            }
        };

        class Replayer {
          public:
            Replayer(const Trace &trace, uint64_t base, const ReplayOptions &options)
                : trace(trace), base(base), options(options), nativeBaseline(liveNativeMappings()) {
                symbols["image"] = base;
                result.ops.resize(trace.ops.size());
            }

            void run(forge_rt_execution *active);

            // Whether every host mapping that the occurrence acquired has been returned.
            bool nativeBalanced() const { return liveNativeMappings() == nativeBaseline; }

            ReplayResult result;

          private:
            bool fail(size_t index, const std::string &message);
            std::optional<uint64_t> resolve(const TraceAddress &address) const;
            bool ingest();
            bool compare(size_t index, const char *phase);

            // The raw result of one runtime call, holding the sentinels until the call writes.
            struct Raw {
                forge_rt_status status = FORGE_RT_OK;
                forge_rt_memory_fault fault = faultSentinel;
                int32_t flag = flagSentinel;
                uint64_t value = valueSentinel;
                void *pointer = nullptr;
                forge_rt_process_result result{}; // The execution result a resolution left.
            };

            Raw perform(const TraceOp &op, uint64_t address, uint64_t output, bool &invalid);
            TraceOutcome interpret(const TraceOp &op, const Raw &raw, uint64_t address,
                                   uint64_t output);
            TraceOutcome interpretScalar(const Raw &raw, uint64_t address);
            void checkContract(const TraceOp &op, const Raw &raw, const TraceOutcome &outcome);
            TraceOutcome breach(const std::string &rule);
            TraceOutcome predict(MemoryModel &target, const TraceOp &op, uint64_t address,
                                 uint64_t output);
            TraceOutcome expectedAfterFailure(const TraceOp &op, uint64_t address, uint64_t output);
            TraceOutcome injected(const TraceOp &op) const;
            bool start();
            void applyControl(const TraceOp &op);
            Raw countedCall(const TraceOp &op, uint64_t address, uint64_t output,
                            ReplayedOp &record, bool recording, bool &invalid);
            bool checkOutcome(size_t index, const TraceOp &op, TraceOutcome &actual,
                              uint64_t address, uint64_t output, bool consumed);
            bool checkDeclared(size_t index, const TraceOp &op, const TraceOutcome &actual);
            bool step(size_t index, const TraceOp &op);
            uint32_t lastError();
            uint32_t readDword(uint64_t address);
            std::set<uint64_t> backingIdentities();

            const Trace &trace;
            uint64_t base;
            const ReplayOptions &options;
            MemoryModel model;
            std::map<std::string, uint64_t> symbols;
            forge_rt_execution *execution = nullptr;
            forge_rt_instance *instance = nullptr;
            forge_rt_thread_token thread = 0;
            forge_rt_invocation_token invocation = 0;
            std::optional<uint64_t> pendingInjection, pendingNativeInjection;
            // Live host mappings before the occurrence, which other occurrences own.
            uint64_t nativeBaseline;
            std::vector<uint8_t> readBuffer;
            // The first contract rule the last call broke, which fails the replay whatever the
            // model predicts.
            std::string violation;
            // The result bytes of the last described query, as stored and as predicted.
            std::vector<uint8_t> observedQuery, predictedQuery;
            // FORGE_MEMORY_TRACE_VERBOSE prints each operation's outcome and allocation count.
            bool verbose = std::getenv("FORGE_MEMORY_TRACE_VERBOSE") != nullptr;
        };

        bool Replayer::fail(size_t index, const std::string &message) {
            result.passed = false;
            result.failure = "trace " + trace.name + " at base " + hexText(base) + ", op " +
                             std::to_string(index) + ": " + message;
            return false;
        }

        std::optional<uint64_t> Replayer::resolve(const TraceAddress &address) const {
            if (address.symbol.empty()) {
                return static_cast<uint64_t>(address.offset);
            }

            const auto found = symbols.find(address.symbol);

            if (found == symbols.end()) {
                return {};
            }

            return found->second + static_cast<uint64_t>(address.offset);
        }

        uint32_t Replayer::lastError() {
            uint32_t error = 0;
            forge_rt_get_last_error(instance, thread, &error);
            return error;
        }

        uint32_t Replayer::readDword(uint64_t address) {
            uint32_t value = 0;
            forge_rt_memory_fault fault{};
            forge_rt_read_guest(instance, thread, invocation, address, 4, &value, 4, &fault);
            return value;
        }

        std::set<uint64_t> Replayer::backingIdentities() {
            const std::lock_guard lock(instance->mutex);
            std::set<uint64_t> identities;

            for (const auto &backing : instance->addressSpace.backings()) {
                identities.insert(backing.id.value);
            }

            return identities;
        }

        // The Windows state that registration published enters the model as observed records.
        bool Replayer::ingest() {
            const std::lock_guard lock(instance->mutex);
            const auto &space = instance->addressSpace;
            uint64_t lastAllocation = 0, lastBacking = 0;

            for (const auto &allocation : space.allocations()) {
                lastAllocation = std::max(lastAllocation, allocation.id.value);
                const auto kind = modelKind(allocation.kind);

                if (!kind || allocation.size > maximumModelAllocation) {
                    return fail(0, "allocation outside the model's domain");
                }

                if (*kind == ModelKind::Image) {
                    continue;
                }

                ModelAllocation record;
                record.id = allocation.id.value;
                record.base = allocation.base;
                record.size = allocation.size;
                record.kind = *kind;
                std::vector<ModelBacking> lent;
                std::vector<ModelView> placed;

                for (const auto &view : space.views(allocation)) {
                    placed.push_back(
                        {view.start, view.size, view.backing.value, view.offset, view.permissions});
                }

                for (const auto &backing : space.backings()) {
                    if (backing.allocation == allocation.id) {
                        ModelBacking copy;
                        copy.id = backing.id.value;
                        copy.size = backing.size;
                        copy.claimed = backing.claim != nullptr;
                        lent.push_back(std::move(copy));
                    }
                }

                model.observe(record, lent, placed);
            }

            for (const auto &backing : space.backings()) {
                lastBacking = std::max(lastBacking, backing.id.value);
            }

            model.observeIdentities(lastAllocation, lastBacking);
            return true;
        }

        bool Replayer::compare(size_t index, const char *phase) {
            ModelRecords runtime;

            {
                const std::lock_guard lock(instance->mutex);
                runtime = observeRecords(instance->addressSpace);

                // Contents of the storage the model tracks, through the canonical bytes.
                for (const auto &expected : model.backingRecords()) {
                    if (!expected.tracksContents) {
                        continue;
                    }

                    const auto *actual = instance->addressSpace.backing(BackingId{expected.id});

                    if (actual && actual->size == expected.size &&
                        std::memcmp(actual->bytes, expected.contents.data(), expected.size) != 0) {
                        return fail(index, std::string(phase) + ": contents of backing " +
                                               std::to_string(expected.id) + " differ");
                    }
                }
            }

            // Every live host mapping that the occurrence acquired backs a reservation that the
            // model holds: a failed or released reservation returned its mapping.
            const auto reservations = std::ranges::count(
                model.allocationRecords(), ModelKind::Reservation, &ModelAllocation::kind);
            const auto live = liveNativeMappings() - nativeBaseline;

            if (live != static_cast<uint64_t>(reservations)) {
                return fail(index, std::string(phase) + ": " + std::to_string(live) +
                                       " live host mappings for " + std::to_string(reservations) +
                                       " reservations");
            }

            const auto expected = model.records();

            if (expected == runtime) {
                return true;
            }

            return fail(index, std::string(phase) + ": state differs\n" +
                                   firstDifference(describe(expected), describe(runtime)));
        }

        // The documented result of an operation whose injected allocation failure was reached.
        TraceOutcome Replayer::injected(const TraceOp &op) const {
            return absolute(op.operation == TraceOperation::Malloc ? Kind::Enomem
                                                                   : Kind::Exhausted);
        }

        // Only the runtime call runs inside the counted window: the harness allocates its
        // buffers before it and interprets the result after it.
        Replayer::Raw Replayer::perform(const TraceOp &op, uint64_t address, uint64_t output,
                                        bool &invalid) {
            Raw raw;

            switch (op.operation) {
            case TraceOperation::Write:
                raw.status =
                    forge_rt_write_guest(instance, thread, invocation, address, op.bytes.size(),
                                         op.bytes.data(), op.bytes.size(), &raw.fault);
                break;
            case TraceOperation::Read:
                raw.status = forge_rt_read_guest(instance, thread, invocation, address, op.size,
                                                 readBuffer.data(), op.size, &raw.fault);
                break;
            case TraceOperation::Resolve:
                raw.pointer = forge_rt_resolve_process_scalar(
                    execution, address, static_cast<uint32_t>(op.size), op.value);
                // A boundary report records an execution result, which would end the
                // occurrence. The replay keeps it and restores the pending result.
                raw.result = execution->result;
                execution->result = {};
                break;
            case TraceOperation::Protect:
                raw.status = forge_rt_virtual_protect(instance, thread, address, op.size, op.value,
                                                      output, &raw.flag, &raw.fault);
                break;
            case TraceOperation::Query:
                raw.status = forge_rt_virtual_query(instance, thread, address, output, op.size,
                                                    &raw.value, &raw.fault);
                break;
            case TraceOperation::Malloc:
                raw.status = forge_rt_msvcrt_malloc(instance, thread, op.size, &raw.value);
                break;
            case TraceOperation::Free:
                raw.status = forge_rt_msvcrt_free(instance, thread, address);
                break;
            case TraceOperation::Reserve: {
                // Reservation has no guest-facing service yet. The replay calls core as a
                // service would: under the instance lock, with allocation failure mapped.
                const auto requested = op.placed ? std::optional(address) : std::nullopt;
                raw.status = withInstance(instance, [&](forge_rt_instance &locked) {
                    return locked.addressSpace.reserve({requested, op.size}, raw.value);
                });
                break;
            }
            case TraceOperation::Release:
                raw.status = withInstance(instance, [&](forge_rt_instance &locked) {
                    return locked.addressSpace.releaseReservation(address);
                });
                break;
            default:
                invalid = true;
                break;
            }

            return raw;
        }

        TraceOutcome Replayer::interpret(const TraceOp &op, const Raw &raw, uint64_t address,
                                         uint64_t output) {
            const auto status = raw.status;
            const auto faulted = [&] {
                if (status == FORGE_RT_GUEST_FAULT) {
                    return absolute(Kind::Fault, raw.fault.address, raw.fault.reason,
                                    raw.fault.access);
                }

                if (status == FORGE_RT_RESOURCE_EXHAUSTED) {
                    return absolute(Kind::Exhausted);
                }

                return absolute(Kind::Invalid, 0, status);
            };

            switch (op.operation) {
            case TraceOperation::Write:
                return status == FORGE_RT_OK ? absolute(Kind::Ok) : faulted();
            case TraceOperation::Read: {
                if (status != FORGE_RT_OK) {
                    return faulted();
                }

                // Bytes the model tracks must read back as the model holds them.
                const auto expected = model.read(address, op.size);
                const bool equal =
                    !expected || std::equal(expected->begin(), expected->end(), readBuffer.begin());
                return absolute(equal ? Kind::Ok : Kind::Invalid);
            }
            case TraceOperation::Resolve:
                return interpretScalar(raw, address);
            case TraceOperation::Protect:
                if (status != FORGE_RT_OK) {
                    return status == FORGE_RT_UNSUPPORTED_PAGE_PROTECTION
                               ? absolute(Kind::Unsupported)
                               : faulted();
                }

                if (raw.flag == 1) {
                    return absolute(Kind::Changed, 0, readDword(output));
                }

                if (raw.flag == 0) {
                    return absolute(Kind::Failed, 0, lastError());
                }

                return breach("VirtualProtect returned " + std::to_string(raw.flag));
            case TraceOperation::Query: {
                if (status != FORGE_RT_OK) {
                    return status == FORGE_RT_UNSUPPORTED_MEMORY_QUERY ? absolute(Kind::Unsupported)
                                                                       : faulted();
                }

                constexpr uint64_t described = 48; // sizeof(MEMORY_BASIC_INFORMATION)

                if (raw.value == 0) {
                    return absolute(Kind::Failed, 0, lastError());
                }

                if (raw.value != described) {
                    return breach("VirtualQuery returned length " + std::to_string(raw.value));
                }

                // The stored description, read back through the runtime's own views.
                observedQuery.assign(described, 0);
                forge_rt_memory_fault fault{};

                if (forge_rt_read_guest(instance, thread, invocation, output, described,
                                        observedQuery.data(), described, &fault) != FORGE_RT_OK) {
                    return breach("the described query output is unreadable");
                }

                return absolute(Kind::Described);
            }
            case TraceOperation::Malloc:
                // A refused block names address zero, so later operations on it stay defined.
                symbols[op.name] = status == FORGE_RT_OK ? raw.value : 0;

                if (status != FORGE_RT_OK) {
                    return faulted();
                }

                if (!raw.value) {
                    return absolute(instance->windows->crtErrno == 12 ? Kind::Enomem
                                                                      : Kind::Invalid);
                }

                return absolute(Kind::Ok, raw.value);
            case TraceOperation::Free:
                return absolute(status == FORGE_RT_OK ? Kind::Ok : Kind::Invalid);
            case TraceOperation::Reserve:
                // A refused reservation names address zero, as a refused heap block does.
                symbols[op.name] = status == FORGE_RT_OK ? raw.value : 0;

                switch (status) {
                case FORGE_RT_OK:
                    return absolute(Kind::Ok, raw.value);
                case FORGE_RT_INVALID_ARGUMENT:
                    return absolute(Kind::Invalid);
                case FORGE_RT_MAPPING_CONFLICT:
                    return absolute(Kind::Conflict);
                default:
                    return faulted();
                }
            case TraceOperation::Release:
                switch (status) {
                case FORGE_RT_OK:
                    return absolute(Kind::Ok);
                case FORGE_RT_INVALID_ARGUMENT:
                    return absolute(Kind::Invalid);
                default:
                    return faulted();
                }
            default:
                return {};
            }
        }

        TraceOutcome Replayer::breach(const std::string &rule) {
            if (violation.empty()) {
                violation = rule;
            }

            return absolute(Kind::Invalid);
        }

        // A resolution returns the canonical byte with the execution result still pending, or
        // null with exactly one terminal diagnostic in the execution result.
        TraceOutcome Replayer::interpretScalar(const Raw &raw, uint64_t address) {
            const auto &diagnostic = raw.result;
            const bool pending = diagnostic.kind == pendingKind &&
                                 diagnostic.status == FORGE_RT_OK && diagnostic.value == 0 &&
                                 sameFault(diagnostic.memory, {}) && diagnostic.fault == 0;

            if (raw.pointer) {
                if (!pending) {
                    return breach("a resolved scalar left an execution result");
                }

                const std::lock_guard lock(instance->mutex);

                for (const auto &view : instance->addressSpace.views()) {
                    if (address >= view.start && address - view.start < view.size) {
                        return view.bytes + (address - view.start) == raw.pointer
                                   ? absolute(Kind::Pointer)
                                   : breach("the scalar pointer is not the canonical byte");
                    }
                }

                return breach("a scalar resolved outside every view");
            }

            if (diagnostic.kind == FORGE_RT_EXECUTION_FAULT &&
                diagnostic.status == FORGE_RT_GUEST_FAULT && diagnostic.value == 0 &&
                diagnostic.fault == FORGE_RT_FAULT_MEMORY) {
                return absolute(Kind::Fault, diagnostic.memory.address, diagnostic.memory.reason,
                                diagnostic.memory.access);
            }

            const bool bare =
                diagnostic.value == 0 && sameFault(diagnostic.memory, {}) && diagnostic.fault == 0;

            if (bare && diagnostic.kind == FORGE_RT_UNSUPPORTED &&
                diagnostic.status == FORGE_RT_OK) {
                return absolute(Kind::Unsupported);
            }

            if (bare && diagnostic.kind == FORGE_RT_RUNTIME_FAILURE &&
                diagnostic.status == FORGE_RT_RESOURCE_EXHAUSTED) {
                return absolute(Kind::Exhausted);
            }

            return breach("an unresolved scalar reported kind " + std::to_string(diagnostic.kind) +
                          ", status " + std::to_string(diagnostic.status));
        }

        // Outputs keep their sentinels unless the call succeeded, the fault record unless the
        // call faulted, the last error unless the call failed in the Windows way and errno
        // unless the CRT reported ENOMEM. Only a resolution may set the execution result.
        void Replayer::checkContract(const TraceOp &op, const Raw &raw,
                                     const TraceOutcome &outcome) {
            if (raw.status != FORGE_RT_GUEST_FAULT && !sameFault(raw.fault, faultSentinel)) {
                breach("the fault record changed without a guest fault");
            }

            if (raw.status != FORGE_RT_OK &&
                (raw.flag != flagSentinel || raw.value != valueSentinel ||
                 std::ranges::any_of(readBuffer,
                                     [](uint8_t byte) { return byte != readSentinel; }))) {
                breach("a host output changed although the call returned " +
                       std::to_string(raw.status));
            }

            if (op.operation != TraceOperation::Resolve && execution->result.kind != pendingKind) {
                breach("a memory service set the execution result");
            }

            if (outcome.kind != Kind::Failed && lastError() != errorSentinel) {
                breach("the last error changed without a Windows failure");
            }

            const auto expectedErrno = outcome.kind == Kind::Enomem ? crtEnomem : errnoSentinel;

            if (instance->windows->crtErrno != expectedErrno) {
                breach("errno is " + std::to_string(instance->windows->crtErrno));
            }
        }

        TraceOutcome Replayer::predict(MemoryModel &target, const TraceOp &op, uint64_t address,
                                       uint64_t output) {
            const auto access = [&](const ModelAccess &checked) {
                return checked.admitted
                           ? absolute(Kind::Ok)
                           : absolute(Kind::Fault, checked.address, checked.reason, checked.access);
            };

            switch (op.operation) {
            case TraceOperation::Write:
                return access(target.write(address, op.bytes));
            case TraceOperation::Read:
                return access(target.access(address, op.size, FORGE_RT_READ));
            case TraceOperation::Resolve: {
                if (target.resolve(address, op.size, op.value)) {
                    return absolute(Kind::Pointer);
                }

                // A refused scalar reports its first byte the access denies. When every byte
                // is accessible, the scalar spans rows or lies on the stack: unsupported.
                const auto boundary = target.access(address, op.size, op.value);
                return boundary.admitted ? absolute(Kind::Unsupported) : access(boundary);
            }
            case TraceOperation::Protect: {
                using Result = ModelProtection::Result;
                const auto outcome = target.protect(address, op.size, op.value, output);

                switch (outcome.result) {
                case Result::Changed:
                    return outcome.stored ? absolute(Kind::Changed, 0, *outcome.stored)
                                          : absolute(Kind::Lost);
                case Result::Failed:
                    return absolute(Kind::Failed, 0, outcome.error);
                default:
                    return absolute(Kind::Unsupported);
                }
            }
            case TraceOperation::Query: {
                using Result = ModelQuery::Result;
                const auto outcome = target.query(address, output, op.size);

                switch (outcome.result) {
                case Result::Described:
                    predictedQuery = outcome.bytes;
                    return absolute(Kind::Described);
                case Result::Failed:
                    return absolute(Kind::Failed, 0, outcome.error);
                case Result::ResultFault:
                    return absolute(Kind::Fault, outcome.fault.address, outcome.fault.reason,
                                    outcome.fault.access);
                default:
                    return absolute(Kind::Unsupported);
                }
            }
            case TraceOperation::Malloc: {
                uint64_t block = 0;

                switch (target.allocateHeap(op.size, block)) {
                case ModelHeapResult::Allocated:
                    return absolute(Kind::Ok, block);
                case ModelHeapResult::Exhausted:
                    return absolute(Kind::Enomem);
                default:
                    return absolute(Kind::Exhausted);
                }
            }
            case TraceOperation::Free:
                return absolute(address == 0 || target.freeHeap(address) ? Kind::Ok
                                                                         : Kind::Invalid);
            case TraceOperation::Reserve: {
                uint64_t reservation = 0;
                const auto requested = op.placed ? std::optional(address) : std::nullopt;

                switch (target.reserve(requested, op.size, reservation)) {
                case ModelReservation::Reserved:
                    return absolute(Kind::Ok, reservation);
                case ModelReservation::Invalid:
                    return absolute(Kind::Invalid);
                case ModelReservation::Conflict:
                    return absolute(Kind::Conflict);
                default:
                    return absolute(Kind::Exhausted);
                }
            }
            case TraceOperation::Release:
                return absolute(target.release(address) ? Kind::Ok : Kind::Invalid);
            default:
                return {};
            }
        }

        // An operation that publishes nothing keeps its result under an allocation failure: a
        // result that discards realization takes precedence over a resource failure. Only an
        // operation that changes a record or tracked contents may report the documented failure.
        TraceOutcome Replayer::expectedAfterFailure(const TraceOp &op, uint64_t address,
                                                    uint64_t output) {
            auto trial = model;
            const auto predicted = predict(trial, op, address, output);

            // The heap acquires block storage before preparation checks identities, so a failure
            // reached under identity exhaustion is the storage refusal.
            if (op.operation == TraceOperation::Malloc && predicted.kind == Kind::Exhausted) {
                return injected(op);
            }

            bool publishes = trial.records() != model.records();
            const auto &before = model.backingRecords();
            const auto &after = trial.backingRecords();

            for (size_t i = 0; !publishes && i < before.size(); ++i) {
                publishes = before[i].contents != after[i].contents;
            }

            return publishes ? injected(op) : predicted;
        }

        bool Replayer::start() {
            if (!model.publishImage(base, trace.image)) {
                return fail(0, "the model refused the image");
            }

            if (forge_rt_current_invocation(instance, thread, &invocation) != FORGE_RT_OK) {
                return fail(0, "no invocation");
            }

            if (!ingest() || !compare(0, "registration")) {
                return false;
            }

            if (verbose) {
                std::fprintf(stderr, "%s @%s registered:\n%s", trace.name.c_str(),
                             hexText(base).c_str(), describe(model.records()).c_str());
            }

            return true;
        }

        // Ceilings and identity counters apply to both sides before the next operation.
        void Replayer::applyControl(const TraceOp &op) {
            const std::lock_guard lock(instance->mutex);
            auto &space = instance->addressSpace;

            if (op.operation == TraceOperation::Limit) {
                const auto ceiling = op.relative ? space.committed() + op.number : op.number;
                AddressSpaceTestAccess::limitCommitment(space, ceiling);
                model.limit(ceiling);
            } else if (op.operation == TraceOperation::Identities) {
                AddressSpaceTestAccess::leaveIdentities(space, op.number);
                model.leaveIdentities(op.number);
            } else {
                AddressSpaceTestAccess::leaveBackingIdentities(space, op.number);
                model.leaveBackingIdentities(op.number);
            }
        }

        // The runtime call alone runs inside the counted window, with any pending injection
        // armed, so the harness's own allocations are never counted or failed.
        Replayer::Raw Replayer::countedCall(const TraceOp &op, uint64_t address, uint64_t output,
                                            ReplayedOp &record, bool recording, bool &invalid) {
            readBuffer.assign(op.operation == TraceOperation::Read ? op.size : 0, readSentinel);
            forge_rt_set_last_error(instance, thread, errorSentinel);
            instance->windows->crtErrno = errnoSentinel;
            execution->result = {};
            violation.clear();
            observedQuery.clear();
            predictedQuery.clear();

            if (recording) {
                startRecording();
            }

            resetAllocationCount();
            resetNativeCount();
            record.injected = pendingInjection.has_value() || pendingNativeInjection.has_value();
            failAllocation(pendingInjection.value_or(0));
            failNativeAcquisition(pendingNativeInjection.value_or(0));
            const auto raw = perform(op, address, output, invalid);
            record.consumed = (pendingInjection && !injectionPending()) ||
                              (pendingNativeInjection && !nativeInjectionPending());
            failAllocation(0);
            failNativeAcquisition(0);
            record.attempts = allocationCount();
            record.nativeAttempts = nativeAcquisitionCount();
            pendingInjection.reset();
            pendingNativeInjection.reset();

            if (recording) {
                pauseRecording();
                record.records = recordedAllocations();
            }

            return raw;
        }

        // The model predicts the outcome, or, when the injected failure was reached, the
        // outcome that failure must produce. A reached failure is transactional, so the model
        // is not advanced.
        bool Replayer::checkOutcome(size_t index, const TraceOp &op, TraceOutcome &actual,
                                    uint64_t address, uint64_t output, bool consumed) {
            const auto expected = consumed ? expectedAfterFailure(op, address, output)
                                           : predict(model, op, address, output);

            if (expected.kind == Kind::Lost && actual.kind == Kind::Changed) {
                actual = expected; // The DWORD itself is compared with the contents.
            }

            if (op.operation == TraceOperation::Malloc && actual.kind == Kind::Ok &&
                expected.kind == Kind::Ok) {
                // Placement is compared through the records, and the symbol is the block.
                actual.address = expected.address;
            }

            if (actual != expected) {
                return fail(index, "outcome: model " + describeOutcome(expected) + ", runtime " +
                                       describeOutcome(actual));
            }

            if (actual.kind == Kind::Described && observedQuery != predictedQuery) {
                return fail(index, "the stored query result differs from the model's");
            }

            return true;
        }

        // The outcome a trace declares is checked independently of the model.
        bool Replayer::checkDeclared(size_t index, const TraceOp &op, const TraceOutcome &actual) {
            if (!op.expected) {
                return true;
            }

            auto declared = *op.expected;

            if (declared.kind == Kind::Fault) {
                const auto at = resolve(declared.address);
                declared.address = {"", at ? static_cast<int64_t>(*at) : -1};
                declared.access = impliedAccess(op);
            }

            // In version 1, null declares a resolution that returned no pointer, whatever
            // terminal diagnostic it left.
            const bool unresolved = actual.kind == Kind::Fault ||
                                    actual.kind == Kind::Unsupported ||
                                    actual.kind == Kind::Exhausted;

            if (op.operation == TraceOperation::Resolve && declared.kind == Kind::Null &&
                unresolved) {
                declared = actual;
            }

            // A declared ok names no block or reservation base: placement is compared with the
            // model through the records.
            const bool places =
                op.operation == TraceOperation::Malloc || op.operation == TraceOperation::Reserve;

            if (places && declared.kind == Kind::Ok) {
                declared.address = actual.address;
            }

            if (declared != actual) {
                return fail(index, "outcome: trace expects " + describeOutcome(declared) +
                                       ", runtime " + describeOutcome(actual));
            }

            return true;
        }

        bool Replayer::step(size_t index, const TraceOp &op) {
            auto &record = result.ops[index];
            const auto address = resolve(op.address);
            const auto output = resolve(op.output);

            if (!address || !output) {
                result.invalid = true;
                return fail(index, "unknown symbol");
            }

            const bool recording = options.recordedOp == index;
            const auto before = recording ? backingIdentities() : std::set<uint64_t>{};
            bool invalid = false;
            const auto raw = countedCall(op, *address, *output, record, recording, invalid);

            if (invalid) {
                return fail(index, "unsupported operation");
            }

            auto actual = interpret(op, raw, *address, *output);
            checkContract(op, raw, actual);

            if (!violation.empty()) {
                return fail(index,
                            "contract: " + violation + "; runtime " + describeOutcome(actual));
            }

            const bool matches =
                checkOutcome(index, op, actual, *address, *output, record.consumed);
            record.outcome = actual;

            if (verbose) {
                std::fprintf(stderr, "%s @%s op %zu: %s, %" PRIu64 " allocations%s\n",
                             trace.name.c_str(), hexText(base).c_str(), index,
                             describeOutcome(actual).c_str(), record.attempts,
                             record.consumed ? ", injected failure reached" : "");
            }

            if (!matches || !checkDeclared(index, op, actual)) {
                return false;
            }

            if (recording) {
                const std::lock_guard lock(instance->mutex);
                record.native = nativeAcquisitions(instance->addressSpace, before, record.records);
            }

            return compare(index, "after operation");
        }

        void Replayer::run(forge_rt_execution *active) {
            execution = active;
            instance = active->instance;
            thread = active->thread;

            if (!start()) {
                return;
            }

            for (size_t index = 0; index < trace.ops.size(); ++index) {
                const auto &op = trace.ops[index];

                if (op.operation == TraceOperation::Inject) {
                    pendingInjection = op.number;
                    continue;
                }

                if (op.operation == TraceOperation::InjectNative) {
                    pendingNativeInjection = op.number;
                    continue;
                }

                if (op.operation == TraceOperation::Limit ||
                    op.operation == TraceOperation::Identities ||
                    op.operation == TraceOperation::BackingIdentities) {
                    applyControl(op);
                    continue;
                }

                if (!step(index, op)) {
                    return;
                }
            }

            result.passed = true;
        }

        Replayer *activeReplay = nullptr;

        void replayEntry(forge_rt_execution *execution) {
            activeReplay->run(execution);
            execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
        }
    } // namespace

    ModelRecords observeRecords(const forge::runtime::AddressSpace &space) {
        using namespace forge::runtime;
        ModelRecords records;

        for (const auto &allocation : space.allocations()) {
            const auto kind = modelKind(allocation.kind);
            records.allocations.push_back({allocation.id.value, allocation.base, allocation.size,
                                           kind ? static_cast<uint64_t>(*kind) : 99});
        }

        for (const auto &backing : space.backings()) {
            records.backings.push_back({backing.id.value, backing.allocation.value, backing.size,
                                        backing.claim ? 1U : 0U});
        }

        for (const auto &view : space.views()) {
            records.views.push_back(
                {view.start, view.size, view.backing.value, view.offset, view.permissions});
        }

        for (const auto &run : space.pageRuns()) {
            records.runs.push_back({run.first, run.last, run.allocation.value,
                                    static_cast<uint8_t>(run.state.commitment),
                                    run.state.permissions});
        }

        for (const auto &range : space.realizedRanges()) {
            records.realized.push_back({range.backing.value, range.first, range.last});
        }

        for (const auto &pages : space.omittedRealizations()) {
            records.omitted.push_back({pages.allocation.value, pages.first, pages.last});
        }

        records.committed = space.committed();
        return records;
    }

    std::vector<uint64_t> nativeAcquisitions(const forge::runtime::AddressSpace &space,
                                             const std::set<uint64_t> &before,
                                             const std::vector<AllocationRecord> &records) {
        using forge::runtime::StorageOwner;
        std::vector<uint64_t> native;

        for (const auto &backing : space.backings()) {
            if (before.contains(backing.id.value) || backing.owner == StorageOwner::Artifact ||
                backing.owner == StorageOwner::Host) {
                continue;
            }

            // A released block's address can be reused by a later attempt.
            for (const auto &attempt : records) {
                const auto *start = static_cast<const uint8_t *>(attempt.block);

                if (start && !attempt.released && backing.bytes >= start &&
                    backing.bytes < start + std::max<size_t>(attempt.size, 1)) {
                    native.push_back(attempt.ordinal);
                }
            }
        }

        std::ranges::sort(native);
        const auto [first, last] = std::ranges::unique(native);
        native.erase(first, last);
        return native;
    }

    std::vector<uint64_t> replayBases(const Trace &trace) {
        const auto mask = trace.alignment - 1;
        const auto top = (highestUser + 1 - trace.image.size) & ~mask;
        // The third base is a page above an alignment boundary when the trace allows it.
        const auto unaligned = (0x123456000 + mask + 1) & ~mask;
        return {0x10000, 0x140000000, unaligned + (trace.alignment == modelPage ? modelPage : 0),
                top};
    }

    ReplayResult replay(const Trace &trace, uint64_t base, const ReplayOptions &options) {
        Replayer replayer(trace, base, options);
        const Artifact artifact(trace.image, base, replayEntry);
        forge_rt_process *process = nullptr;

        if (forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) != FORGE_RT_OK) {
            replayer.result.failure = "process creation failed";
            return replayer.result;
        }

        const auto registered = forge_rt_process_register(process, artifact.descriptor());

        if (registered != FORGE_RT_OK) {
            replayer.result.failure =
                "trace " + trace.name + ": registration failed with " + std::to_string(registered);
            forge_rt_process_destroy(process);
            return replayer.result;
        }

        activeReplay = &replayer;
        forge_rt_process_result outcome{};
        const auto ran = forge_rt_process_run(process, nullptr, &outcome);
        activeReplay = nullptr;
        const auto destroyed = forge_rt_process_destroy(process);

        // Process retirement returns every host mapping that a reservation still owned.
        if ((destroyed != FORGE_RT_OK || !replayer.nativeBalanced()) && replayer.result.passed) {
            replayer.result.passed = false;
            replayer.result.failure =
                "trace " + trace.name + ": destroy returned " + std::to_string(destroyed) +
                (replayer.nativeBalanced() ? "" : " and a host mapping outlived the occurrence");
        }

        if (options.recordedOp) {
            // Every block the recorded operation acquired is released by teardown.
            for (const auto &attempt : stopRecording()) {
                if (attempt.block && !attempt.released && replayer.result.passed) {
                    replayer.result.passed = false;
                    replayer.result.failure = "trace " + trace.name + ": allocation " +
                                              std::to_string(attempt.ordinal) + " (" +
                                              std::to_string(attempt.size) +
                                              " bytes) of the recorded operation outlived the "
                                              "occurrence";
                }
            }
        }

        if ((ran != FORGE_RT_OK || outcome.kind != FORGE_RT_RETURNED) && replayer.result.passed) {
            replayer.result.passed = false;
            replayer.result.failure = "trace " + trace.name + ": the occurrence did not return";
        }

        return replayer.result;
    }
} // namespace forge::test
