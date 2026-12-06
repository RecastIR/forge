#include "verify.h"

#include "../research/json_line.h"
#include "allocation_failure.h"
#include "candidates.h"
#include "guest_space.h"
#include "reference_model.h"
#include "traces.h"

#include <cstring>
#include <map>
#include <memory>
#include <new>
#include <stdexcept>
#include <string>
#include <vector>

#if defined(__has_feature)
#if __has_feature(address_sanitizer)
#define FORGE_RESEARCH_ASAN 1
#endif
#endif

namespace forge::research {
    namespace {
        constexpr uint64_t megabyte = UINT64_C(1) << 20U;
        constexpr uint64_t gigabyte = UINT64_C(1) << 30U;
        // A 64 KiB-aligned base, a high base one guest page past a 64 KiB boundary, and a base
        // that is not aligned to any host page larger than the guest page.
        constexpr uint64_t lowBase = UINT64_C(0x10000000);
        constexpr uint64_t highBase = UINT64_C(0x7ffc00001000);
        constexpr uint64_t oddBase = UINT64_C(0x234567000);
#ifdef FORGE_RESEARCH_ASAN
        // The sanitizer shadows every reserved byte, so the untouched reservation is smaller.
        constexpr uint64_t largeBytes = 256 * megabyte;
#else
        constexpr uint64_t largeBytes = 8 * gigabyte;
#endif

        struct Finding {
            bool passed = true;
            std::string detail;

            void fail(std::string message) {
                if (passed) {
                    passed = false;
                    detail = std::move(message);
                }
            }
        };

        std::string hex(uint64_t value) {
            char buffer[24];
            std::snprintf(buffer, sizeof(buffer), "0x%llx", static_cast<unsigned long long>(value));
            return buffer;
        }

        std::string describe(const Outcome &outcome) {
            return "status " + std::to_string(static_cast<int>(outcome.status)) + " reason " +
                   std::to_string(static_cast<int>(outcome.reason)) + " address " +
                   hex(outcome.address) + " value " + hex(outcome.value);
        }

        constexpr Outcome ok(uint64_t value = 0) {
            return {Status::Ok, FaultReason::None, 0, value};
        }

        // One candidate under test: a host shim, a store, the shared guest space and the views
        // a trace captured.
        class Subject {
          public:
            Subject(std::string_view candidate, Defect defect, StoreDefect storeDefect)
                : store(makeStore(candidate, host, storeDefect)),
                  space(std::make_unique<GuestSpace>(*store, defect)) {
                // A negative control reads storage a correct candidate would never expose.
                host.setPoisoning(defect == Defect::None && storeDefect == StoreDefect::None);
            }

            Outcome apply(const Op &op, const ReferenceModel &reference, Finding &finding);
            void compareState(const ReferenceModel &reference, Finding &finding) const;
            void checkAccounting(const ReferenceModel &reference, Finding &finding) const;
            // Destroy the guest space, then the store, and check nothing native is left.
            void tearDown(Finding &finding);

            Host host;
            std::unique_ptr<BackingStore> store;
            std::unique_ptr<GuestSpace> space;

          private:
            Outcome span(const Op &op, const ReferenceModel &reference, Finding &finding) const;
            Outcome slotOp(const Op &op);
            void checkCongruence(const View &view, Finding &finding) const;

            struct Held {
                View view;
                bool borrowed = false;
            };

            std::map<uint32_t, Held> views;
        };

        void Subject::checkCongruence(const View &view, Finding &finding) const {
            const uint64_t modulus = store->congruence();
            const auto native = reinterpret_cast<uintptr_t>(view.native);

            if (modulus < 16 || native % modulus != view.guest % modulus) {
                finding.fail("native bytes are not congruent to guest " + hex(view.guest) +
                             " modulo " + std::to_string(modulus));
            }
        }

        // Walk the candidate's native spans over the range and compare every byte with the
        // reference. The result is the number of accessible bytes covered, which must equal the
        // reference's logical extent however the candidate's storage is cut.
        Outcome Subject::span(const Op &op, const ReferenceModel &reference,
                              Finding &finding) const {
            uint64_t covered = 0;

            while (covered < op.size) {
                const uint64_t address = op.address + covered;
                const Resolution piece = space->resolve(address, op.permissions);

                if (piece.outcome.status != Status::Ok) {
                    return covered == 0 ? piece.outcome : ok(covered);
                }

                checkCongruence(piece.view, finding);
                const uint64_t size = std::min(piece.view.extent, op.size - covered);

                if (size == 0) {
                    finding.fail("resolution returned an empty extent at " + hex(address));
                    return ok(covered);
                }

                for (uint64_t index = 0; index < size; ++index) {
                    if (piece.view.native[index] != reference.byteAt(address + index)) {
                        finding.fail("span byte differs at " + hex(address + index));
                        return ok(covered + index);
                    }
                }

                covered += size;
            }

            return ok(covered);
        }

        Outcome Subject::slotOp(const Op &op) {
            const auto held = views.find(op.slot);
            const bool present = held != views.end();

            if (op.kind == OpKind::Validate) {
                return ok(present && space->validate(held->second.view) ? 1 : 0);
            }

            if (op.kind == OpKind::Borrow) {
                if (!present || held->second.borrowed || !space->borrow(held->second.view)) {
                    return ok(0);
                }

                held->second.borrowed = true;
                return ok(1);
            }

            if (!present || !held->second.borrowed) {
                return statusOnly(Status::Rejected);
            }

            if (op.kind == OpKind::ReadBorrow) {
                uint64_t value = 0;
                std::memcpy(&value, held->second.view.native, sizeof(value));
                return ok(value);
            }

            held->second.borrowed = false;
            space->endBorrow(held->second.view.backing);
            return ok();
        }

        Outcome Subject::apply(const Op &op, const ReferenceModel &reference, Finding &finding) {
            switch (op.kind) {
            case OpKind::Reserve:
                return statusOnly(space->reserve(op.address, op.size));
            case OpKind::Commit:
                return statusOnly(space->commit(op.address, op.size, op.permissions));
            case OpKind::Protect:
                return statusOnly(space->protect(op.address, op.size, op.permissions));
            case OpKind::Decommit:
                return statusOnly(space->decommit(op.address, op.size));
            case OpKind::Release:
                return statusOnly(space->release(op.address));
            case OpKind::Load:
                return space->load(op.address, op.width);
            case OpKind::Store:
                return space->store(op.address, op.width, op.value);
            case OpKind::Span:
                return span(op, reference, finding);
            case OpKind::Written:
                return ok(space->written(op.address) ? 1 : 0);
            case OpKind::Capture: {
                const Resolution resolved = space->resolve(op.address, readAccess);
                views.erase(op.slot);

                if (resolved.outcome.status == Status::Ok) {
                    checkCongruence(resolved.view, finding);
                    views[op.slot].view = resolved.view;
                }

                return resolved.outcome;
            }
            default:
                return slotOp(op);
            }
        }

        Outcome applyReference(ReferenceModel &reference, const Op &op) {
            switch (op.kind) {
            case OpKind::Reserve:
                return reference.reserve(op.address, op.size);
            case OpKind::Commit:
                return reference.commit(op.address, op.size, op.permissions);
            case OpKind::Protect:
                return reference.protect(op.address, op.size, op.permissions);
            case OpKind::Decommit:
                return reference.decommit(op.address, op.size);
            case OpKind::Release:
                return reference.release(op.address);
            case OpKind::Load:
                return reference.load(op.address, op.width);
            case OpKind::Store:
                return reference.store(op.address, op.width, op.value);
            case OpKind::Span:
                return reference.span(op.address, op.permissions, op.size);
            case OpKind::Written:
                return reference.written(op.address);
            case OpKind::Capture:
                return reference.capture(op.slot, op.address);
            case OpKind::Validate:
                return reference.validate(op.slot);
            case OpKind::Borrow:
                return reference.borrow(op.slot);
            case OpKind::ReadBorrow:
                return reference.readBorrow(op.slot);
            default:
                return reference.endBorrow(op.slot);
            }
        }

        void Subject::checkAccounting(const ReferenceModel &reference, Finding &finding) const {
            const LogicalAccounting logical = space->accounting();
            const uint64_t backed = store->accounting().backedBytes;

            if (logical.reservedBytes != reference.reservedBytes() ||
                logical.committedBytes != reference.committedBytes()) {
                finding.fail("guest reserved or committed bytes differ from the reference");
            }

            // A borrower may hold storage the guest already gave up. Without one, the store
            // backs exactly the committed pages.
            const bool exact = reference.openBorrows() == 0;

            if (backed < logical.committedBytes || (exact && backed != logical.committedBytes)) {
                finding.fail("store backs " + std::to_string(backed) + " bytes for " +
                             std::to_string(logical.committedBytes) + " committed");
            }

            if (const uint64_t pages = store->inconsistencies(); pages != 0) {
                finding.fail("the store's own records contradict each other for " +
                             std::to_string(pages) + " backed pages");
            }
        }

        // Every committed reference page must be accessible with the same permission, bytes and
        // written flag, and the pages around it must agree on being inaccessible.
        void Subject::compareState(const ReferenceModel &reference, Finding &finding) const {
            for (const auto &[address, page] : reference.pages()) {
                const Resolution resolved = space->resolve(address, readAccess);
                const bool readable = (page.permissions & readAccess) != 0;
                const bool writable =
                    space->resolve(address, writeAccess).outcome.status == Status::Ok;

                if (writable != ((page.permissions & writeAccess) != 0)) {
                    finding.fail("write permission differs at " + hex(address));
                }

                if (!readable) {
                    if (resolved.outcome.reason != FaultReason::Protection) {
                        finding.fail("a no-access page is not a protection fault at " +
                                     hex(address));
                    }

                    continue;
                }

                if (resolved.outcome.status != Status::Ok || resolved.view.extent < guestPage) {
                    finding.fail("a committed readable page does not resolve at " + hex(address));
                    continue;
                }

                if (std::memcmp(resolved.view.native, page.bytes.data(), guestPage) != 0) {
                    finding.fail("page contents differ at " + hex(address));
                }

                if (space->written(address) != page.written) {
                    finding.fail("written flag differs at " + hex(address));
                }
            }

            for (const auto &[address, page] : reference.pages()) {
                for (const uint64_t neighbor : {address - guestPage, address + guestPage}) {
                    const bool committed = reference.pages().count(neighbor) != 0;
                    const Status status = space->resolve(neighbor, readAccess).outcome.status;

                    if (!committed && status == Status::Ok) {
                        finding.fail("an uncommitted page resolves at " + hex(neighbor));
                    }
                }
            }
        }

        void Subject::tearDown(Finding &finding) {
            views.clear();
            space.reset();

            if (store->accounting().backedBytes != 0) {
                finding.fail("the store still backs pages after the guest space is destroyed");
            }

            store.reset();

            if (host.live() != 0) {
                finding.fail(std::to_string(host.live()) +
                             " native acquisitions outlive the store");
            }
        }

        bool mutates(OpKind kind) {
            return kind == OpKind::Reserve || kind == OpKind::Commit || kind == OpKind::Protect ||
                   kind == OpKind::Decommit || kind == OpKind::Release || kind == OpKind::EndBorrow;
        }

        // Run one trace on the reference and the candidate in lockstep.
        Finding runTrace(const Trace &trace, std::string_view candidate, Defect defect,
                         StoreDefect storeDefect) {
            Finding finding;
            ReferenceModel reference;
            Subject subject(candidate, defect, storeDefect);

            for (size_t index = 0; index < trace.ops.size() && finding.passed; ++index) {
                const Op &op = trace.ops[index];
                const Outcome actual = subject.apply(op, reference, finding);
                const Outcome expected = applyReference(reference, op);

                if (!(actual == expected)) {
                    finding.fail("operation " + std::to_string(index) + " (" +
                                 std::string(opName(op.kind)) + " at " + hex(op.address) +
                                 "): expected " + describe(expected) + ", got " + describe(actual));
                }

                if (finding.passed && mutates(op.kind)) {
                    subject.checkAccounting(reference, finding);
                }
            }

            if (finding.passed) {
                subject.compareState(reference, finding);
            }

            subject.tearDown(finding);
            return finding;
        }

        std::vector<Outcome> referenceOutcomes(const Trace &trace) {
            ReferenceModel reference;
            std::vector<Outcome> outcomes;
            outcomes.reserve(trace.ops.size());

            for (const Op &op : trace.ops) {
                outcomes.push_back(applyReference(reference, op));
            }

            return outcomes;
        }

        // The reference must give a rebased trace the same outcomes, moved by the same delta.
        bool rebasesCleanly(const Trace &original, const Trace &moved, uint64_t delta) {
            std::vector<Outcome> expected = referenceOutcomes(original);
            const std::vector<Outcome> actual = referenceOutcomes(moved);

            for (Outcome &outcome : expected) {
                if (outcome.status == Status::Fault) {
                    outcome.address += delta;
                }
            }

            return expected == actual;
        }

        struct Suite {
            std::vector<Trace> scripted; // At the low base only.
            std::vector<Trace> all;      // Scripted and random, at every base.
            bool rebasing = true;
        };

        Suite buildSuite() {
            Suite suite;
            suite.scripted = scriptedTraces(lowBase, largeBytes);
            std::vector<Trace> originals = suite.scripted;

            for (const uint64_t seed : {UINT64_C(1), UINT64_C(2), UINT64_C(3)}) {
                originals.push_back(randomTrace(seed, lowBase, 20000));
            }

            for (const Trace &trace : originals) {
                suite.all.push_back(trace);
                const Trace high = rebase(trace, highBase - lowBase, "@high");
                const Trace odd = rebase(trace, oddBase - lowBase, "@odd");
                suite.rebasing = suite.rebasing &&
                                 rebasesCleanly(trace, high, highBase - lowBase) &&
                                 rebasesCleanly(trace, odd, oddBase - lowBase);
                suite.all.push_back(high);
                suite.all.push_back(odd);
            }

            return suite;
        }

        void emitVerify(const Trace &trace, std::string_view candidate, std::string_view result,
                        std::string_view detail) {
            JsonLine line;
            line.string("type", "verify")
                .string("trace", trace.name)
                .count("seed", trace.seed)
                .string("candidate", candidate)
                .count("operations", trace.ops.size())
                .string("result", result);

            if (!detail.empty()) {
                line.string("detail", detail);
            }

            line.emit();
        }

        // How the traces that put several guest states inside one host page fared.
        struct MixedPageTally {
            uint64_t passed = 0;
            uint64_t failed = 0;

            void count(const Trace &trace, bool tracePassed) {
                if (trace.name.rfind("mixed-page-group", 0) == 0) {
                    passed += tracePassed ? 1 : 0;
                    failed += tracePassed ? 0 : 1;
                }
            }
        };

        bool verifyCandidate(const CandidateSpec &spec, const Suite &suite, MixedPageTally &tally) {
            bool passed = true;

            for (const Trace &trace : suite.all) {
                const bool untouched = trace.name.rfind("untouched-reservation", 0) == 0;

                // The eager control would materialize the whole untouched reservation.
                if (untouched && spec.eager && largeBytes > gigabyte) {
                    emitVerify(trace, spec.name, "not run",
                               "the candidate materializes every reserved byte");
                    continue;
                }

                const Finding finding = runTrace(trace, spec.name, Defect::None, StoreDefect::None);
                emitVerify(trace, spec.name, finding.passed ? "passed" : "failed", finding.detail);
                tally.count(trace, finding.passed);
                passed = passed && finding.passed;
            }

            return passed;
        }

        // --- Properties that a trace comparison cannot express ---------------------------

        void emitProperty(std::string_view name, std::string_view candidate,
                          std::string_view result, std::string_view detail, uint64_t first = 0,
                          uint64_t second = 0) {
            JsonLine line;
            line.string("type", "property")
                .string("property", name)
                .string("candidate", candidate)
                .string("result", result)
                .count("first", first)
                .count("second", second);

            if (!detail.empty()) {
                line.string("detail", detail);
            }

            line.emit();
        }

        // A large untouched reservation materializes no backing, and its metadata does not grow
        // with its size. A few committed pages cost a few granules.
        bool sparseReservation(const CandidateSpec &spec) {
            if (spec.eager && largeBytes > gigabyte) {
                emitProperty("sparse-reservation", spec.name, "not run",
                             "the candidate materializes every reserved byte");
                return true;
            }

            Finding finding;
            Subject subject(spec.name, Defect::None, StoreDefect::None);
            const LogicalAccounting emptyLogical = subject.space->accounting();

            if (subject.space->reserve(lowBase, largeBytes) != Status::Ok) {
                finding.fail("the reservation failed");
            }

            const Accounting reserved = subject.store->accounting();
            const LogicalAccounting logical = subject.space->accounting();
            const uint64_t metadata = reserved.metadataBytes + logical.metadataBytes;

            if (reserved.backedBytes != 0 || logical.committedBytes != 0) {
                finding.fail("an untouched reservation has committed or backed bytes");
            }

            if (metadata - emptyLogical.metadataBytes > 1024) {
                finding.fail("metadata for one untouched reservation is " +
                             std::to_string(metadata));
            }

            // Ordinary allocation acquires nothing until a page is committed.
            const bool ordinary =
                spec.family == "ordinary-chunks" || spec.family == "bounded-arenas";

            if (ordinary && (reserved.capacityBytes != 0 || subject.host.live() != 0)) {
                finding.fail("an untouched reservation acquired native storage");
            }

            const uint64_t pages = largeBytes / guestPage;

            for (const uint64_t index : {UINT64_C(0), pages / 2 + 5, pages - 1}) {
                if (subject.space->commit(lowBase + index * guestPage, guestPage, readWrite) !=
                    Status::Ok) {
                    finding.fail("a sparse commit failed");
                }
            }

            const Accounting sparse = subject.store->accounting();
            const uint64_t sparseMetadata =
                sparse.metadataBytes + subject.space->accounting().metadataBytes;

            if (sparse.backedBytes != 3 * guestPage) {
                finding.fail("three committed pages are not backed by exactly three pages");
            }

            if (ordinary && sparse.capacityBytes > 3 * megabyte) {
                finding.fail("three committed pages hold " + std::to_string(sparse.capacityBytes));
            }

            if (sparseMetadata > 4096) {
                finding.fail("metadata for three sparse pages is " +
                             std::to_string(sparseMetadata));
            }

            subject.tearDown(finding);
            emitProperty("sparse-reservation", spec.name, finding.passed ? "passed" : "failed",
                         finding.detail, largeBytes, sparseMetadata);
            return finding.passed;
        }

        // --- Failed transactions ----------------------------------------------------------

        // One mutation to fail, and the operations that set up the state before it.
        struct Transaction {
            std::string_view name;
            std::vector<Op> setup;
            Op target;
        };

        // A multi-page commit over a partly committed range. Three disjoint runs need backing.
        Transaction partialCommit() {
            constexpr uint64_t reservedPages = 1024;
            constexpr uint64_t targetPages = 600;
            std::vector<Op> setup{
                {OpKind::Reserve, lowBase, reservedPages * guestPage},
                {OpKind::Commit, lowBase + 4 * guestPage, 4 * guestPage, readWrite},
                {OpKind::Store, lowBase + 4 * guestPage, 0, 0, 8, 0x0102030405060708ULL},
                {OpKind::Store, lowBase + 8 * guestPage - 8, 0, 0, 8, 0x1112131415161718ULL},
                {OpKind::Commit, lowBase + 20 * guestPage, 2 * guestPage, readAccess},
            };
            const Op target{OpKind::Commit, lowBase, targetPages * guestPage, readWrite};
            return {"commit", std::move(setup), target};
        }

        // Every page of [0, 64) committed and marked at both ends, then decommitted in four
        // disjoint holes, with [56, 64) made read-only. With a host page of four guest pages,
        // the holes at 9 and 21 share host pages with committed neighbors and the holes at 16
        // and 40 cover whole host pages.
        std::vector<Op> holedSetup() {
            std::vector<Op> setup{
                {OpKind::Reserve, lowBase, 128 * guestPage},
                {OpKind::Commit, lowBase, 64 * guestPage, readWrite},
            };

            for (uint64_t page = 0; page < 64; ++page) {
                const uint64_t address = lowBase + page * guestPage;
                setup.push_back({OpKind::Store, address, 0, 0, 8, 0xa500000000000000ULL | page});
                setup.push_back({OpKind::Store, address + guestPage - 8, 0, 0, 8,
                                 0x5a00000000000000ULL | page});
            }

            for (const PageRun hole :
                 {PageRun{9, 2}, PageRun{16, 4}, PageRun{21, 2}, PageRun{40, 8}}) {
                setup.push_back(
                    {OpKind::Decommit, lowBase + hole.first * guestPage, hole.count * guestPage});
            }

            setup.push_back({OpKind::Protect, lowBase + 56 * guestPage, 8 * guestPage, readAccess});
            return setup;
        }

        // Recommit the four holes in one commit over [8, 52). The recommitted pages must read
        // zero, and the committed pages around them keep their bytes and permissions.
        Transaction recommit() {
            const Op target{OpKind::Commit, lowBase + 8 * guestPage, 44 * guestPage, readWrite};
            return {"recommit", holedSetup(), target};
        }

        // Decommit [8, 52) around the holes, which retires five disjoint committed runs.
        Transaction holedDecommit() {
            const Op target{OpKind::Decommit, lowBase + 8 * guestPage, 44 * guestPage};
            return {"decommit", holedSetup(), target};
        }

        Transaction reservation() {
            const Op target{OpKind::Reserve, lowBase, 128 * guestPage};
            return {"reserve", {}, target};
        }

        void prepare(const Transaction &transaction, Subject &subject, ReferenceModel &reference,
                     Finding &finding) {
            for (const Op &op : transaction.setup) {
                const Outcome actual = subject.apply(op, reference, finding);

                if (!(actual == applyReference(reference, op))) {
                    finding.fail("transaction setup diverged from the reference");
                }
            }
        }

        // Guest state and native resources. Metadata size is left out on purpose: staging
        // reserves container capacity before it acquires anything, and a failed operation keeps
        // that spare capacity. It holds no guest state and no native storage.
        struct Snapshot {
            LogicalAccounting logical;
            Accounting store; // Includes claimed storage, so a forgotten staged claim shows.
            uint64_t live;
            uint64_t hostAccess; // Net bytes the store enabled, modulo 2^64.

            bool operator==(const Snapshot &) const = default;
        };

        Snapshot snapshot(const Subject &subject) {
            const Host::Counters &counters = subject.host.counters();
            Snapshot result{subject.space->accounting(), subject.store->accounting(),
                            subject.host.live(), counters.enabledBytes - counters.disabledBytes};
            result.logical.metadataBytes = 0;
            result.store.metadataBytes = 0;
            return result;
        }

        // A fallible host step, or an ordinary allocation such as bookkeeping growth.
        enum class Injection : uint8_t { HostStep, Allocation };

        void inject(Subject &subject, Injection injection, uint64_t failAt) {
            if (injection == Injection::HostStep) {
                subject.host.failAfter(failAt);
            } else {
                failAllocationAfter(failAt);
            }
        }

        void stopInjecting(Subject &subject) {
            subject.host.neverFail();
            neverFailAllocation();
        }

        // The target under injection. An allocation failure that escapes the guest space is
        // reported as an outcome no operation returns.
        Outcome applyInjected(Subject &subject, const Transaction &transaction,
                              const ReferenceModel &reference, Finding &finding,
                              Injection injection, uint64_t failAt) {
            Outcome outcome = statusOnly(Status::Fault);
            inject(subject, injection, failAt);

            try {
                outcome = subject.apply(transaction.target, reference, finding);
            } catch (const std::bad_alloc &) {
                // Recording the finding allocates, so the injection stops first.
                stopInjecting(subject);
                finding.fail("an allocation failure escaped the guest space");
            }

            stopInjecting(subject);
            return outcome;
        }

        // Fail the target at one fallible step. Nothing may be published, nothing staged may
        // remain, and the same target must then succeed.
        Finding injectFailure(std::string_view candidate, Defect defect,
                              const Transaction &transaction, Injection injection,
                              uint64_t failAt) {
            Finding finding;
            ReferenceModel reference;
            Subject subject(candidate, defect, StoreDefect::None);
            prepare(transaction, subject, reference, finding);
            const Snapshot before = snapshot(subject);
            const Outcome failed =
                applyInjected(subject, transaction, reference, finding, injection, failAt);

            if (!(failed == statusOnly(Status::HostFailure))) {
                finding.fail("the " + std::string(transaction.name) +
                             " did not report the injected failure");
            }

            if (!(snapshot(subject) == before)) {
                finding.fail("accounting changed across a failed " + std::string(transaction.name));
            }

            subject.compareState(reference, finding);
            subject.checkAccounting(reference, finding);
            const Outcome retried = subject.apply(transaction.target, reference, finding);

            if (!(retried == applyReference(reference, transaction.target))) {
                finding.fail("the " + std::string(transaction.name) +
                             " did not succeed after the failure was removed");
            }

            subject.compareState(reference, finding);
            subject.checkAccounting(reference, finding);
            subject.tearDown(finding);
            return finding;
        }

        // How many fallible steps of one kind the target takes for this candidate.
        uint64_t fallibleSteps(std::string_view candidate, const Transaction &transaction,
                               Injection injection) {
            Finding finding;
            ReferenceModel reference;
            Subject subject(candidate, Defect::None, StoreDefect::None);
            prepare(transaction, subject, reference, finding);
            const uint64_t before = subject.host.counters().fallibleSteps;
            const Outcome outcome =
                applyInjected(subject, transaction, reference, finding, injection, UINT64_MAX);
            const uint64_t allocations = allocationsSinceArmed();

            if (!finding.passed || !(outcome == applyReference(reference, transaction.target))) {
                throw std::logic_error("the transaction target does not succeed");
            }

            if (injection == Injection::Allocation) {
                return allocations;
            }

            return subject.host.counters().fallibleSteps - before;
        }

        // A failed reservation publishes no allocation.
        Finding failedReservation(std::string_view candidate) {
            Finding finding;
            Subject subject(candidate, Defect::None, StoreDefect::None);
            const Snapshot before = snapshot(subject);
            subject.host.failAfter(0);
            const Status status = subject.space->reserve(lowBase, 64 * guestPage);
            subject.host.neverFail();

            if (status != Status::HostFailure || !(snapshot(subject) == before)) {
                finding.fail("a failed reservation was published or left storage behind");
            }

            if (subject.space->reserve(lowBase, 64 * guestPage) != Status::Ok) {
                finding.fail("the reservation did not succeed after the failure was removed");
            }

            subject.tearDown(finding);
            return finding;
        }

        // Fail the first, middle and last fallible host step of the target.
        bool hostStepFailures(const CandidateSpec &spec, const Transaction &transaction,
                              std::string_view property, uint64_t steps) {
            bool passed = true;
            uint64_t previous = UINT64_MAX;

            for (const uint64_t failAt : {UINT64_C(0), steps / 2, steps - 1}) {
                if (failAt == previous) {
                    continue;
                }

                previous = failAt;
                const Finding finding = injectFailure(spec.name, Defect::None, transaction,
                                                      Injection::HostStep, failAt);
                emitProperty(property, spec.name, finding.passed ? "passed" : "failed",
                             finding.detail, failAt, steps);
                passed = passed && finding.passed;
            }

            return passed;
        }

        bool transactionFailure(const CandidateSpec &spec) {
            const Transaction transaction = partialCommit();
            const uint64_t steps = fallibleSteps(spec.name, transaction, Injection::HostStep);

            // A candidate that should acquire at commit and took no fallible step would skip
            // the injection below without having been tested.
            if (steps == 0 && spec.commitAcquires) {
                emitProperty("failed-commit", spec.name, "failed",
                             "the commit took no fallible host step");
                return false;
            }

            // Candidates that acquire the whole range at reservation have nothing to fail at
            // commit. Their fallible step is the reservation itself.
            if (steps == 0) {
                emitProperty("failed-commit", spec.name, "not constructible",
                             "commit acquires no host resource for this candidate");
                const Finding reservation = failedReservation(spec.name);
                emitProperty("failed-reservation", spec.name,
                             reservation.passed ? "passed" : "failed", reservation.detail);
                return reservation.passed;
            }

            return hostStepFailures(spec, transaction, "failed-commit", steps);
        }

        // Recommit can need host access again. Candidates that kept everything it needs have
        // no host step to fail.
        bool recommitFailure(const CandidateSpec &spec) {
            const Transaction transaction = recommit();
            const uint64_t steps = fallibleSteps(spec.name, transaction, Injection::HostStep);

            if (steps == 0) {
                emitProperty("failed-recommit", spec.name, "not constructible",
                             "recommit acquires no host resource for this candidate");
                return true;
            }

            return hostStepFailures(spec, transaction, "failed-recommit", steps);
        }

        // Fail the target at each of its allocations in turn. Every failure must be reported as
        // a host failure that changed nothing, and the target must then succeed.
        bool allocationFailures(const CandidateSpec &spec, const Transaction &transaction) {
            const std::string property = "allocation-failure-" + std::string(transaction.name);
            const uint64_t allocations =
                fallibleSteps(spec.name, transaction, Injection::Allocation);

            if (allocations == 0) {
                emitProperty(property, spec.name, "not constructible",
                             "the operation makes no allocation");
                return true;
            }

            Finding combined;

            for (uint64_t failAt = 0; failAt < allocations; ++failAt) {
                const Finding finding = injectFailure(spec.name, Defect::None, transaction,
                                                      Injection::Allocation, failAt);

                if (!finding.passed) {
                    combined.fail("allocation " + std::to_string(failAt) + ": " + finding.detail);
                }
            }

            emitProperty(property, spec.name, combined.passed ? "passed" : "failed",
                         combined.detail, allocations);
            return combined.passed;
        }

        bool bookkeepingFailures(const CandidateSpec &spec) {
            bool passed = true;

            for (const Transaction &transaction :
                 {reservation(), partialCommit(), recommit(), holedDecommit()}) {
                passed = allocationFailures(spec, transaction) && passed;
            }

            return passed;
        }

        // A mapping request the host cannot satisfy fails cleanly, without injection.
        bool unsatisfiableMapping(const CandidateSpec &spec) {
            if (spec.family != "native-vm") {
                return true;
            }

            Finding finding;
            Host host;
            const std::unique_ptr<BackingStore> store = makeStore(spec.name, host);
            const uint64_t pages = (UINT64_C(1) << 62U) / guestPage;

            if (store->reserve(1, 0, pages)) {
                finding.fail("the host mapped 2^62 bytes");
            }

            if (store->accounting().units != 0 || host.live() != 0) {
                finding.fail("a failed mapping left a unit or a mapping behind");
            }

            emitProperty("unsatisfiable-mapping", spec.name, finding.passed ? "passed" : "failed",
                         finding.detail);
            return finding.passed;
        }

        // --- Negative controls ------------------------------------------------------------

        void emitControl(std::string_view name, std::string_view candidate, bool detected,
                         std::string_view how) {
            JsonLine()
                .string("type", "negative-control")
                .string("control", name)
                .string("candidate", candidate)
                .string("result", detected ? "detected" : "undetected")
                .string("detail", how)
                .emit();
        }

        // A defective candidate must fail at least one scripted trace.
        bool traceControl(std::string_view name, std::string_view candidate, Defect defect,
                          StoreDefect storeDefect, const Suite &suite) {
            for (const Trace &trace : suite.scripted) {
                std::string how;

                try {
                    const Finding finding = runTrace(trace, candidate, defect, storeDefect);
                    how = finding.passed ? "" : finding.detail;
                } catch (const std::logic_error &error) {
                    how = std::string("invariant violation: ") + error.what();
                }

                if (!how.empty()) {
                    emitControl(name, candidate, true, trace.name + ": " + how);
                    return true;
                }
            }

            emitControl(name, candidate, false, "every scripted trace passed");
            return false;
        }

        bool publicationControl(std::string_view candidate) {
            std::string how;

            try {
                const Finding finding = injectFailure(candidate, Defect::PartialPublication,
                                                      partialCommit(), Injection::HostStep, 0);
                how = finding.passed ? "" : finding.detail;
            } catch (const std::logic_error &error) {
                how = std::string("invariant violation: ") + error.what();
            }

            emitControl("partial-publication", candidate, !how.empty(),
                        how.empty() ? "the failed commit looked clean" : how);
            return !how.empty();
        }

        bool runControls(const Suite &suite) {
            // The 64 KiB chunk keeps storage for a decommitted page on every supported host
            // page size, so these controls do not depend on the host.
            const bool stale = traceControl("stale-recommit", "chunk-64k", Defect::None,
                                            StoreDefect::SkipRecommitZero, suite);
            const bool follows =
                traceControl("access-follows-storage", "chunk-64k", Defect::AccessFollowsStorage,
                             StoreDefect::None, suite);
            const bool recycled = traceControl("recycled-identity", "chunk-4k",
                                               Defect::RecycledIdentity, StoreDefect::None, suite);
            const bool span = traceControl("span-ignores-placement", "arena-1m",
                                           Defect::SpanIgnoresPlacement, StoreDefect::None, suite);
            const bool partial = publicationControl("chunk-4k");
            // Advice is lazy, so no guest read shows it. The store's self-check must.
            const bool advice =
                traceControl("advice-on-shared-host-page", "vm-mmap+madv-free", Defect::None,
                             StoreDefect::AdviseSharedHostPage, suite);
            return stale && follows && recycled && span && partial && advice;
        }

        // The mixed-page traces exercise adjacent guest pages inside one host page only when
        // the discovered host page is larger than the guest page. The result is theirs.
        void emitHostPageGroup(const MixedPageTally &tally) {
            const Host host;
            const uint64_t perHostPage = host.pageSize() / guestPage;

            if (perHostPage == 1) {
                emitProperty("host-page-group", "all", "not constructible",
                             "the host page equals the guest page", host.pageSize(), perHostPage);
                return;
            }

            const bool passed = tally.failed == 0 && tally.passed != 0;
            const std::string detail = std::to_string(tally.passed) + " of " +
                                       std::to_string(tally.passed + tally.failed) +
                                       " mixed-page-group runs passed";
            emitProperty("host-page-group", "all", passed ? "passed" : "failed", detail,
                         host.pageSize(), perHostPage);
        }

        // The mapped candidates under every other host reclamation mode. Advice changes no
        // guest-visible state, so each variant must pass the same traces.
        bool verifyVariants(const Suite &suite, MixedPageTally &tally) {
            bool passed = true;

            for (const std::string_view variant : reclaimVariants()) {
                for (const Trace &trace : suite.all) {
                    // The large untouched reservation says nothing about advice.
                    if (trace.name.rfind("untouched-reservation", 0) == 0) {
                        continue;
                    }

                    const Finding finding =
                        runTrace(trace, variant, Defect::None, StoreDefect::None);
                    emitVerify(trace, variant, finding.passed ? "passed" : "failed",
                               finding.detail);
                    tally.count(trace, finding.passed);
                    passed = passed && finding.passed;
                }
            }

            return passed;
        }
    } // namespace

    bool runVerification() {
        const Suite suite = buildSuite();
        bool passed = suite.rebasing;
        JsonLine()
            .string("type", "verify")
            .string("trace", "rebasing")
            .count("seed", 0)
            .string("candidate", "reference")
            .count("operations", suite.all.size())
            .string("result", suite.rebasing ? "passed" : "failed")
            .emit();

        MixedPageTally tally;

        for (const CandidateSpec &spec : candidates()) {
            passed = verifyCandidate(spec, suite, tally) && passed;
            passed = sparseReservation(spec) && passed;
            passed = transactionFailure(spec) && passed;
            passed = recommitFailure(spec) && passed;
            passed = bookkeepingFailures(spec) && passed;
            passed = unsatisfiableMapping(spec) && passed;
        }

        passed = verifyVariants(suite, tally) && passed;
        emitHostPageGroup(tally);
        return runControls(suite) && passed;
    }
} // namespace forge::research
