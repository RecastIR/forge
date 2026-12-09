#include "memory_trace.h"

#include <forge/runtime.h>

#include <algorithm>
#include <cerrno>
#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <sstream>

namespace forge::test {
    namespace {
        using Tokens = std::vector<std::string>;

        Tokens split(const std::string &line) {
            Tokens tokens;
            std::istringstream stream(line);
            std::string token;

            while (stream >> token) {
                tokens.push_back(token);
            }

            return tokens;
        }

        std::optional<uint64_t> number(const std::string &text) {
            if (text.empty() || text[0] == '-' || text[0] == '+') {
                return {};
            }

            errno = 0;
            char *end = nullptr;
            const auto value = std::strtoull(text.c_str(), &end, 0);

            if (errno != 0 || *end != '\0') {
                return {};
            }

            return value;
        }

        std::optional<uint32_t> permissions(const std::string &text) {
            if (text == "r") {
                return FORGE_RT_READ;
            }

            if (text == "rw") {
                return FORGE_RT_READ | FORGE_RT_WRITE;
            }

            if (text == "w") {
                return FORGE_RT_WRITE;
            }

            return {};
        }

        std::string permissionText(uint32_t value) {
            switch (value) {
            case FORGE_RT_READ:
                return "r";
            case FORGE_RT_WRITE:
                return "w";
            default:
                return "rw";
            }
        }

        // symbol[+|-offset], or a bare number.
        std::optional<TraceAddress> address(const std::string &text) {
            if (const auto absolute = number(text)) {
                return TraceAddress{"", static_cast<int64_t>(*absolute)};
            }

            const auto sign = text.find_first_of("+-");
            TraceAddress parsed{text.substr(0, sign), 0};

            if (parsed.symbol.empty()) {
                return {};
            }

            if (sign != std::string::npos) {
                const auto magnitude = number(text.substr(sign + 1));

                if (!magnitude || *magnitude > INT64_MAX) {
                    return {};
                }

                parsed.offset = static_cast<int64_t>(*magnitude);

                if (text[sign] == '-') {
                    parsed.offset = -parsed.offset;
                }
            }

            return parsed;
        }

        std::string addressText(const TraceAddress &value) {
            char text[64];

            if (value.symbol.empty()) {
                std::snprintf(text, sizeof(text), "0x%" PRIx64,
                              static_cast<uint64_t>(value.offset));
                return text;
            }

            if (value.offset == 0) {
                return value.symbol;
            }

            const auto magnitude = value.offset < 0 ? 0 - static_cast<uint64_t>(value.offset)
                                                    : static_cast<uint64_t>(value.offset);
            std::snprintf(text, sizeof(text), "%s%c0x%" PRIx64, value.symbol.c_str(),
                          value.offset < 0 ? '-' : '+', magnitude);
            return text;
        }

        std::string hex(uint64_t value) {
            char text[32];
            std::snprintf(text, sizeof(text), "0x%" PRIx64, value);
            return text;
        }

        std::optional<std::vector<uint8_t>> byteString(const std::string &text) {
            if (text.size() % 2 != 0 || text.empty()) {
                return {};
            }

            std::vector<uint8_t> bytes;

            for (size_t i = 0; i < text.size(); i += 2) {
                const auto byte = number("0x" + text.substr(i, 2));

                if (!byte) {
                    return {};
                }

                bytes.push_back(static_cast<uint8_t>(*byte));
            }

            return bytes;
        }

        std::optional<TraceOutcome> outcome(const Tokens &tokens, size_t at) {
            using Kind = TraceOutcome::Kind;
            const auto remaining = tokens.size() - at;

            if (remaining == 0) {
                return {};
            }

            const auto &word = tokens[at];
            const auto simple = [&](Kind kind) -> std::optional<TraceOutcome> {
                if (remaining != 1) {
                    return {};
                }

                return TraceOutcome{kind, {}, 0};
            };

            if (word == "fault" && remaining == 3) {
                const auto where = address(tokens[at + 1]);
                const auto &reason = tokens[at + 2];
                uint32_t code = 0;

                if (reason == "unmapped") {
                    code = FORGE_RT_FAULT_UNMAPPED;
                } else if (reason == "permission") {
                    code = FORGE_RT_FAULT_PERMISSION;
                }

                if (!where || code == 0) {
                    return {};
                }

                return TraceOutcome{Kind::Fault, *where, code};
            }

            if ((word == "failed" || word == "changed") && remaining == 2) {
                const auto value = number(tokens[at + 1]);

                if (!value || *value > UINT32_MAX) {
                    return {};
                }

                return TraceOutcome{word == "failed" ? Kind::Failed : Kind::Changed,
                                    {},
                                    static_cast<uint32_t>(*value)};
            }

            const std::pair<const char *, Kind> words[]{{"ok", Kind::Ok},
                                                        {"exhausted", Kind::Exhausted},
                                                        {"unsupported", Kind::Unsupported},
                                                        {"pointer", Kind::Pointer},
                                                        {"null", Kind::Null},
                                                        {"enomem", Kind::Enomem},
                                                        {"invalid", Kind::Invalid},
                                                        {"lost", Kind::Lost},
                                                        {"described", Kind::Described},
                                                        {"conflict", Kind::Conflict}};

            for (const auto &[text, kind] : words) {
                if (word == text) {
                    return simple(kind);
                }
            }

            return {};
        }

        // Parse one operation, whose optional expectation follows "->".
        std::optional<TraceOp> operation(const Tokens &all) {
            const auto arrow = std::find(all.begin(), all.end(), "->");
            const Tokens tokens(all.begin(), arrow);
            TraceOp op;

            if (tokens.empty()) {
                return {};
            }

            if (arrow != all.end()) {
                const Tokens tail(arrow, all.end());
                op.expected = outcome(tail, 1);

                if (!op.expected) {
                    return {};
                }
            }

            const auto &word = tokens[0];
            const auto count = tokens.size();
            const auto at = [&](size_t index) { return address(tokens[index]); };
            const auto value = [&](size_t index) { return number(tokens[index]); };

            if (word == "write" && count == 3) {
                const auto where = at(1);
                const auto bytes = byteString(tokens[2]);

                if (!where || !bytes) {
                    return {};
                }

                op.operation = TraceOperation::Write;
                op.address = *where;
                op.bytes = *bytes;
                return op;
            }

            if ((word == "read" || word == "resolve") && count == (word == "read" ? 3U : 4U)) {
                const auto where = at(1);
                const auto size = value(2);

                if (!where || !size) {
                    return {};
                }

                op.operation = word == "read" ? TraceOperation::Read : TraceOperation::Resolve;
                op.address = *where;
                op.size = *size;

                if (op.operation == TraceOperation::Resolve) {
                    const auto access = permissions(tokens[3]);

                    if (!access || *size == 0 || *size > 8) {
                        return {};
                    }

                    op.value = *access;
                }

                return op;
            }

            if (word == "protect" && count == 5) {
                const auto where = at(1), output = at(4);
                const auto size = value(2), protection = value(3);

                if (!where || !output || !size || !protection || *protection > UINT32_MAX) {
                    return {};
                }

                op.operation = TraceOperation::Protect;
                op.address = *where;
                op.size = *size;
                op.value = static_cast<uint32_t>(*protection);
                op.output = *output;
                return op;
            }

            if (word == "query" && count == 4) {
                const auto target = at(1), output = at(2);
                const auto length = value(3);

                if (!target || !output || !length) {
                    return {};
                }

                op.operation = TraceOperation::Query;
                op.address = *target;
                op.output = *output;
                op.size = *length;
                return op;
            }

            if (word == "malloc" && count == 3) {
                const auto size = value(2);
                const auto name = address(tokens[1]);

                if (!size || !name || name->offset != 0 || tokens[1] == "image") {
                    return {};
                }

                op.operation = TraceOperation::Malloc;
                op.name = tokens[1];
                op.size = *size;
                return op;
            }

            if (word == "free" && count == 2) {
                const auto where = at(1);

                if (!where) {
                    return {};
                }

                op.operation = TraceOperation::Free;
                op.address = *where;
                return op;
            }

            if (word == "reserve" && (count == 3 || count == 5)) {
                const auto size = value(2);
                const auto name = address(tokens[1]);
                const auto requested = count == 5 ? at(4) : std::optional<TraceAddress>{};

                if (!size || !name || name->offset != 0 || tokens[1] == "image" ||
                    (count == 5 && (tokens[3] != "at" || !requested))) {
                    return {};
                }

                op.operation = TraceOperation::Reserve;
                op.name = tokens[1];
                op.size = *size;
                op.placed = count == 5;
                op.address = requested.value_or(TraceAddress{});
                return op;
            }

            if (word == "release" && count == 2) {
                const auto where = at(1);

                if (!where) {
                    return {};
                }

                op.operation = TraceOperation::Release;
                op.address = *where;
                return op;
            }

            if (word == "limit" && count == 2) {
                op.operation = TraceOperation::Limit;
                op.relative = tokens[1][0] == '+';
                const auto ceiling = number(op.relative ? tokens[1].substr(1) : tokens[1]);

                if (!ceiling || op.expected) {
                    return {};
                }

                op.number = *ceiling;
                return op;
            }

            const std::pair<const char *, TraceOperation> counters[]{
                {"identities", TraceOperation::Identities},
                {"backing-identities", TraceOperation::BackingIdentities},
                {"inject", TraceOperation::Inject},
                {"inject-native", TraceOperation::InjectNative}};

            for (const auto &[text, kind] : counters) {
                if (word == text && count == 2 && !op.expected) {
                    const auto parsed = value(1);

                    if (!parsed) {
                        return {};
                    }

                    op.operation = kind;
                    op.number = *parsed;
                    return op;
                }
            }

            return {};
        }

        // Header and image declaration lines. Returns false for a malformed line.
        bool declaration(const Tokens &tokens, Trace &trace, bool &imageSeen) {
            const auto &word = tokens[0];
            const auto count = tokens.size();
            auto &image = trace.image;

            if (word == "name" && count == 2) {
                trace.name = tokens[1];
                return true;
            }

            if (word == "alignment" && count == 2 && !imageSeen) {
                const auto alignment = number(tokens[1]);

                // A power of two from a page to 64 KiB, the alignment of the lowest base.
                if (!alignment || *alignment < modelPage || *alignment > 0x10000 ||
                    (*alignment & (*alignment - 1))) {
                    return false;
                }

                trace.alignment = *alignment;
                return true;
            }

            if (word == "image" && (count == 3 || count == 5) && !imageSeen) {
                const auto version = number(tokens[1]);
                const auto size = number(tokens[2]);

                if (!version || *version < 6 || *version > 7 || !size || *size == 0 ||
                    *size > maximumModelAllocation || (*size & modelPageMask)) {
                    return false;
                }

                image.version = static_cast<uint32_t>(*version);
                image.size = *size;

                if (count == 5) {
                    const auto headers = number(tokens[4]);

                    if (tokens[3] != "headers" || !headers || *headers > UINT32_MAX) {
                        return false;
                    }

                    image.sizeOfHeaders = static_cast<uint32_t>(*headers);
                }

                imageSeen = true;
                return true;
            }

            if (word == "section" && count == 4 && imageSeen) {
                const auto rva = number(tokens[1]), size = number(tokens[2]);
                const auto attributes = permissions(tokens[3]);

                if (!rva || !size || !attributes || *rva > UINT32_MAX || *size > UINT32_MAX) {
                    return false;
                }

                image.sections.push_back(
                    {static_cast<uint32_t>(*rva), static_cast<uint32_t>(*size), *attributes});
                return true;
            }

            if (word == "template" && (count == 3 || count == 5) && imageSeen) {
                const auto size = number(tokens[1]);
                const bool immutable = tokens[2] == "immutable";

                if (!size || *size == 0 || *size > maximumModelAllocation ||
                    (!immutable && tokens[2] != "writable")) {
                    return false;
                }

                uint64_t fill = 0;

                if (count == 5) {
                    const auto parsed = number(tokens[4]);

                    if (tokens[3] != "fill" || !parsed || *parsed > 0xff) {
                        return false;
                    }

                    fill = *parsed;
                }

                image.templates.push_back(
                    {*size, immutable, std::vector<uint8_t>(*size, static_cast<uint8_t>(fill))});
                return true;
            }

            if (word == "row" && count == 6 && imageSeen) {
                const auto rva = number(tokens[1]), size = number(tokens[2]);
                const auto backing = number(tokens[3]), offset = number(tokens[4]);
                const auto access = permissions(tokens[5]);

                if (!rva || !size || !backing || !offset || !access ||
                    *backing >= image.templates.size()) {
                    return false;
                }

                image.rows.push_back(
                    {*rva, *size, static_cast<uint32_t>(*backing), *offset, *access});
                return true;
            }

            return false;
        }

        bool declares(const std::string &word) {
            return word == "name" || word == "alignment" || word == "image" || word == "section" ||
                   word == "template" || word == "row";
        }
    } // namespace

    std::optional<Trace> parseTrace(const std::string &text, std::string &error) {
        std::istringstream lines(text);
        std::string line;
        Trace trace;
        bool versioned = false, imageSeen = false;
        unsigned number = 0;

        while (std::getline(lines, line)) {
            ++number;
            const auto tokens = split(line.substr(0, line.find('#')));

            if (tokens.empty()) {
                continue;
            }

            if (!versioned) {
                if (tokens.size() != 2 || tokens[0] != "forge-memory-trace" ||
                    tokens[1] != std::to_string(traceFormatVersion)) {
                    error = "line " + std::to_string(number) + ": expected forge-memory-trace " +
                            std::to_string(traceFormatVersion);
                    return {};
                }

                versioned = true;
                continue;
            }

            bool parsed = false;

            if (declares(tokens[0])) {
                parsed = trace.ops.empty() && declaration(tokens, trace, imageSeen);
            } else if (imageSeen) {
                auto op = operation(tokens);
                parsed = op.has_value();

                if (op) {
                    trace.ops.push_back(std::move(*op));
                }
            }

            if (!parsed) {
                error = "line " + std::to_string(number) + ": malformed or misplaced: " + line;
                return {};
            }
        }

        if (!versioned || !imageSeen || trace.name.empty()) {
            error = "missing version, name or image";
            return {};
        }

        return trace;
    }

    std::string formatOutcome(const TraceOutcome &outcome) {
        using Kind = TraceOutcome::Kind;

        switch (outcome.kind) {
        case Kind::Ok:
            return "ok";
        case Kind::Fault:
            return "fault " + addressText(outcome.address) +
                   (outcome.number == FORGE_RT_FAULT_UNMAPPED ? " unmapped" : " permission");
        case Kind::Exhausted:
            return "exhausted";
        case Kind::Unsupported:
            return "unsupported";
        case Kind::Failed:
            return "failed " + std::to_string(outcome.number);
        case Kind::Pointer:
            return "pointer";
        case Kind::Null:
            return "null";
        case Kind::Enomem:
            return "enomem";
        case Kind::Invalid:
            return "invalid";
        case Kind::Changed:
            return "changed " + std::to_string(outcome.number);
        case Kind::Lost:
            return "lost";
        case Kind::Described:
            return "described";
        case Kind::Conflict:
            return "conflict";
        }

        return "?";
    }

    std::string describeOutcome(const TraceOutcome &outcome) {
        auto text = formatOutcome(outcome);

        if (outcome.kind != TraceOutcome::Kind::Fault) {
            return text;
        }

        const auto access = outcome.access;
        const bool named = access == FORGE_RT_READ || access == FORGE_RT_WRITE ||
                           access == (FORGE_RT_READ | FORGE_RT_WRITE);
        return text + " (access " + (named ? permissionText(access) : hex(access)) + ")";
    }

    std::string formatTrace(const Trace &trace) {
        std::string text = "forge-memory-trace " + std::to_string(traceFormatVersion) + "\n";
        text += "name " + trace.name + "\n";

        if (trace.alignment != modelPage) {
            text += "alignment " + hex(trace.alignment) + "\n";
        }

        const auto &image = trace.image;
        text += "image " + std::to_string(image.version) + " " + hex(image.size);

        if (image.sizeOfHeaders) {
            text += " headers " + hex(image.sizeOfHeaders);
        }

        text += '\n';

        for (const auto &section : image.sections) {
            text += "section " + hex(section.rva) + " " + hex(section.size) + " " +
                    permissionText(section.attributes) + "\n";
        }

        for (const auto &source : image.templates) {
            text +=
                "template " + hex(source.size) + (source.immutable ? " immutable" : " writable");
            const uint64_t fill = source.initial.empty() ? 0 : source.initial.front();
            text += fill ? " fill " + hex(fill) + "\n" : "\n";
        }

        for (const auto &row : image.rows) {
            text += "row " + hex(row.rva) + " " + hex(row.size) + " " +
                    std::to_string(row.backing) + " " + hex(row.offset) + " " +
                    permissionText(row.permissions) + "\n";
        }

        for (const auto &op : trace.ops) {
            switch (op.operation) {
            case TraceOperation::Write: {
                text += "write " + addressText(op.address) + " ";
                char byte[3];

                for (const auto value : op.bytes) {
                    std::snprintf(byte, sizeof(byte), "%02x", value);
                    text += byte;
                }

                break;
            }
            case TraceOperation::Read:
                text += "read " + addressText(op.address) + " " + hex(op.size);
                break;
            case TraceOperation::Resolve:
                text += "resolve " + addressText(op.address) + " " + std::to_string(op.size) + " " +
                        permissionText(op.value);
                break;
            case TraceOperation::Protect:
                text += "protect " + addressText(op.address) + " " + hex(op.size) + " " +
                        hex(op.value) + " " + addressText(op.output);
                break;
            case TraceOperation::Query:
                text += "query " + addressText(op.address) + " " + addressText(op.output) + " " +
                        hex(op.size);
                break;
            case TraceOperation::Malloc:
                text += "malloc " + op.name + " " + hex(op.size);
                break;
            case TraceOperation::Free:
                text += "free " + addressText(op.address);
                break;
            case TraceOperation::Reserve:
                text += "reserve " + op.name + " " + hex(op.size);

                if (op.placed) {
                    text += " at " + addressText(op.address);
                }

                break;
            case TraceOperation::Release:
                text += "release " + addressText(op.address);
                break;
            case TraceOperation::Limit:
                text += "limit " + std::string(op.relative ? "+" : "") + hex(op.number);
                break;
            case TraceOperation::Identities:
                text += "identities " + std::to_string(op.number);
                break;
            case TraceOperation::BackingIdentities:
                text += "backing-identities " + std::to_string(op.number);
                break;
            case TraceOperation::Inject:
                text += "inject " + std::to_string(op.number);
                break;
            case TraceOperation::InjectNative:
                text += "inject-native " + std::to_string(op.number);
                break;
            }

            if (const auto &expected = op.expected; expected.has_value()) {
                text += " -> " + formatOutcome(*expected);
            }

            text += '\n';
        }

        return text;
    }
} // namespace forge::test
