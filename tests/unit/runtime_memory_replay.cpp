#include "runtime_memory_replay.h"

#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/instance.h"
#include "../support/address_space_test_access.h"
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

        // The observation of a production outcome: absolute fault address, error or value.
        TraceOutcome absolute(Kind kind, uint64_t address = 0, uint32_t number = 0) {
            return {kind, {"", static_cast<int64_t>(address)}, number};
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
                : trace(trace), base(base), options(options) {
                symbols["image"] = base;
                result.ops.resize(trace.ops.size());
            }

            void run(forge_rt_execution *active);
            ReplayResult result;

          private:
            bool fail(size_t index, const std::string &message);
            std::optional<uint64_t> resolve(const TraceAddress &address) const;
            bool ingest();
            bool compare(size_t index, const char *phase);

            // The raw result of one runtime call.
            struct Raw {
                forge_rt_status status = FORGE_RT_OK;
                forge_rt_memory_fault fault{};
                int32_t flag = -1;
                uint64_t value = UINT64_MAX;
                void *pointer = nullptr;
            };

            Raw perform(const TraceOp &op, uint64_t address, uint64_t output, bool &invalid);
            TraceOutcome interpret(const TraceOp &op, const Raw &raw, uint64_t address,
                                   uint64_t output);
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
            std::optional<uint64_t> pendingInjection;
            std::vector<uint8_t> readBuffer;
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

            const auto expected = model.records();

            if (expected == runtime) {
                return true;
            }

            return fail(index, std::string(phase) + ": state differs\n" +
                                   firstDifference(describe(expected), describe(runtime)));
        }

        // The documented result of an operation whose injected allocation failure was reached.
        TraceOutcome Replayer::injected(const TraceOp &op) const {
            switch (op.operation) {
            case TraceOperation::Malloc:
                return absolute(Kind::Enomem);
            case TraceOperation::Resolve:
                return absolute(Kind::Null);
            default:
                return absolute(Kind::Exhausted);
            }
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
                // A boundary report records an execution fault, which would end the occurrence.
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
                instance->windows->crtErrno = 0;
                raw.status = forge_rt_msvcrt_malloc(instance, thread, op.size, &raw.value);
                break;
            case TraceOperation::Free:
                raw.status = forge_rt_msvcrt_free(instance, thread, address);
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
                    return absolute(Kind::Fault, raw.fault.address, raw.fault.reason);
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
                return absolute(raw.pointer ? Kind::Pointer : Kind::Null);
            case TraceOperation::Protect:
                if (status == FORGE_RT_OK) {
                    return raw.flag ? absolute(Kind::Changed, 0, readDword(output))
                                    : absolute(Kind::Failed, 0, lastError());
                }

                return status == FORGE_RT_UNSUPPORTED_PAGE_PROTECTION ? absolute(Kind::Unsupported)
                                                                      : faulted();
            case TraceOperation::Query:
                if (status == FORGE_RT_OK) {
                    return raw.value ? absolute(Kind::Described)
                                     : absolute(Kind::Failed, 0, lastError());
                }

                return status == FORGE_RT_UNSUPPORTED_MEMORY_QUERY ? absolute(Kind::Unsupported)
                                                                   : faulted();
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
            default:
                return {};
            }
        }

        TraceOutcome Replayer::predict(MemoryModel &target, const TraceOp &op, uint64_t address,
                                       uint64_t output) {
            const auto access = [&](const ModelAccess &checked) {
                return checked.admitted ? absolute(Kind::Ok)
                                        : absolute(Kind::Fault, checked.address, checked.reason);
            };

            switch (op.operation) {
            case TraceOperation::Write:
                return access(target.write(address, op.bytes));
            case TraceOperation::Read:
                return access(target.access(address, op.size, FORGE_RT_READ));
            case TraceOperation::Resolve:
                return absolute(target.resolve(address, op.size, op.value) ? Kind::Pointer
                                                                           : Kind::Null);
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
                    return absolute(Kind::Described);
                case Result::Failed:
                    return absolute(Kind::Failed, 0, outcome.error);
                case Result::ResultFault:
                    return absolute(Kind::Fault, outcome.fault.address, outcome.fault.reason);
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
            readBuffer.assign(op.operation == TraceOperation::Read ? op.size : 0, 0);

            if (recording) {
                startRecording();
            }

            resetAllocationCount();
            record.injected = pendingInjection.has_value();
            failAllocation(pendingInjection.value_or(0));
            const auto raw = perform(op, address, output, invalid);
            record.consumed = record.injected && !injectionPending();
            failAllocation(0);
            record.attempts = allocationCount();
            pendingInjection.reset();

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
                return fail(index, "outcome: model " + formatOutcome(expected) + ", runtime " +
                                       formatOutcome(actual));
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
            }

            if (op.operation == TraceOperation::Malloc && declared.kind == Kind::Ok) {
                declared.address = actual.address;
            }

            if (declared != actual) {
                return fail(index, "outcome: trace expects " + formatOutcome(*op.expected) +
                                       ", runtime " + formatOutcome(actual));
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
            const bool matches =
                checkOutcome(index, op, actual, *address, *output, record.consumed);
            record.outcome = actual;

            if (verbose) {
                std::fprintf(stderr, "%s @%s op %zu: %s, %" PRIu64 " allocations%s\n",
                             trace.name.c_str(), hexText(base).c_str(), index,
                             formatOutcome(actual).c_str(), record.attempts,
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
        forge_rt_process_destroy(process);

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
