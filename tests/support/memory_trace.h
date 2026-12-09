#pragma once

#include "memory_model.h"

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

// Version 1 of the guest-memory operation trace, a line-oriented text format for qualification
// only. docs/testing.md describes it. Addresses are symbolic, relative to the image base or to
// a heap block or reservation that an earlier operation named, so a trace replays unchanged at
// any guest base.
namespace forge::test {
    inline constexpr int traceFormatVersion = 1;

    struct TraceAddress {
        // "image", a heap block or reservation name, or empty for an absolute address.
        std::string symbol;
        int64_t offset = 0;

        bool operator==(const TraceAddress &) const = default;
    };

    struct TraceOutcome {
        enum class Kind : uint8_t {
            Ok,
            Fault,
            Exhausted,
            Unsupported,
            Failed,
            Pointer,
            Null,
            Enomem,
            Invalid,
            Changed,
            Lost, // A successful protection change that made its own output inaccessible.
            Described,
            Conflict, // A reservation whose explicit range overlaps a live allocation.
        };

        Kind kind = Kind::Ok;
        TraceAddress address; // The faulting byte.
        uint32_t number = 0;  // The fault reason, the Windows error or the old protection.
        // The access a fault reports. The text leaves it out: the operation implies it.
        uint32_t access = 0;

        bool operator==(const TraceOutcome &) const = default;
    };

    enum class TraceOperation : uint8_t {
        Write,
        Read,
        Resolve,
        Protect,
        Query,
        Malloc,
        Free,
        Reserve,
        Release,
        Limit, // Controls follow: they apply to later operations and have no outcome.
        Identities,
        BackingIdentities,
        Inject,
        InjectNative,
    };

    struct TraceOp {
        TraceOperation operation = TraceOperation::Read;
        // Accessed bytes, protected range, query target, released base or requested base.
        TraceAddress address;
        TraceAddress output; // Protection or query output.
        // Read, resolve or protection size, query length, malloc or reservation size.
        uint64_t size = 0;
        uint32_t value = 0; // Protection flags, or resolve access.
        std::vector<uint8_t> bytes;
        std::string name;      // The heap block a malloc or the reservation a reserve names.
        uint64_t number = 0;   // Ceiling, remaining identities or injected ordinal.
        bool relative = false; // A ceiling above the current account.
        bool placed = false;   // A reservation at the requested base rather than a chosen one.
        std::optional<TraceOutcome> expected;
    };

    struct Trace {
        std::string name;
        // The SectionAlignment the image needs from its base. A version 7 image whose headers
        // end pages before its first section is valid only at bases aligned to more than a page.
        uint64_t alignment = modelPage;
        ModelImage image;
        std::vector<TraceOp> ops;
    };

    // Parse version 1. Returns nothing and sets error for any malformed or unsupported line.
    std::optional<Trace> parseTrace(const std::string &text, std::string &error);
    std::string formatTrace(const Trace &trace);
    std::string formatOutcome(const TraceOutcome &outcome);
    // The outcome with the fields its text leaves out, for diagnostics.
    std::string describeOutcome(const TraceOutcome &outcome);
} // namespace forge::test
