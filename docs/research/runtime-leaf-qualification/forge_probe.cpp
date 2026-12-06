// Original RTP.2a research harness; no upstream implementation is copied here.
#include "forge/process.h"
#include "runtime/src/compat/process_state.h"
#include "runtime/src/core/instance.h"

#include <algorithm>
#include <array>
#include <bit>
#include <cerrno>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <iterator>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
    static_assert(std::endian::native == std::endian::little);
    constexpr uint64_t corpusBase = 0x10000;
    constexpr int32_t resultSentinel = 0x1234567;
    constexpr uint32_t errorSentinel = 0xfedcba98;
    constexpr int32_t errnoSentinel = 123;

    void require(bool condition, const char *message) {
        if (!condition) {
            throw std::runtime_error(message);
        }
    }

    void checked(forge_rt_status status) { require(status == FORGE_RT_OK, "runtime API failed"); }

    struct Pair {
        uint64_t left, right;
    };

    struct Corpus {
        std::vector<uint8_t> bytes;
        std::vector<Pair> pairs;
        std::vector<int32_t> results;
        size_t hostErrnoChanges = 0;
    };

    Corpus *activeCorpus = nullptr; // One synchronous, trusted native test entry only.

    uint32_t readLength(std::istream &input) {
        uint32_t length = 0;
        input.read(reinterpret_cast<char *>(&length), sizeof(length));
        require(input.good() && length && length <= 1048576, "invalid corpus length");
        return length;
    }

    uint64_t readString(std::istream &input, Corpus &corpus) {
        const auto length = readLength(input);
        const auto offset = corpus.bytes.size();
        corpus.bytes.resize(offset + length);
        input.read(reinterpret_cast<char *>(corpus.bytes.data() + offset), length);
        require(input.good(), "truncated corpus");
        const auto first = corpus.bytes.begin() + static_cast<ptrdiff_t>(offset);
        require(std::find(first, corpus.bytes.end(), uint8_t{0}) != corpus.bytes.end(),
                "corpus string has no NUL");
        return corpusBase + offset;
    }

    Corpus loadCorpus(const char *path) {
        std::ifstream input(path, std::ios::binary);
        require(input.good(), "cannot open corpus");
        Corpus corpus;
        for (size_t index = 0; index < 65590; ++index) {
            const auto left = readString(input, corpus);
            const auto right = readString(input, corpus);
            corpus.pairs.push_back({left, right});
        }
        require(input.peek() == std::char_traits<char>::eof(), "extra corpus bytes");
        corpus.results.reserve(corpus.pairs.size());
        return corpus;
    }

    void corpusEntry(forge_rt_execution *execution) {
        auto &corpus = *activeCorpus;
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        require(instance->windows != nullptr, "missing managed Windows state");
        for (const auto pair : corpus.pairs) {
            checked(forge_rt_set_last_error(instance, thread, errorSentinel));
            instance->windows->crtErrno = errnoSentinel; // Test-private sentinel setup.
            forge_rt_memory_fault fault{11, 12, 13};
            int32_t result = resultSentinel;
            errno = 191; // Incidental host state is recorded separately.
            const auto status = forge_rt_msvcrt_strcmp(instance, thread, pair.left, pair.right,
                                                       &result, &fault);
            corpus.hostErrnoChanges += errno != 191;
            checked(status);
            uint32_t lastError = 0;
            checked(forge_rt_get_last_error(instance, thread, &lastError));
            require(lastError == errorSentinel, "guest last error changed");
            require(instance->windows->crtErrno == errnoSentinel, "guest errno changed");
            require(fault.address == 11 && fault.access == 12 && fault.reason == 13,
                    "successful call changed fault output");
            corpus.results.push_back(result);
        }
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, corpus.pairs.size(), {}, 0};
    }

    void runCorpus(Corpus &corpus) {
        const forge_rt_backing backing{corpus.bytes.size(), corpus.bytes.data(), nullptr, 0};
        const forge_rt_region_template region{corpusBase, corpus.bytes.size(), 0, 0, FORGE_RT_READ};
        const forge_rt_import imports[]{{"msvcrt.dll", "strcmp"}, {"msvcrt.dll", "_errno"}};
        const forge_rt_artifact artifact{
            .version = FORGE_RT_ARTIFACT_VERSION, .base = corpusBase,
            .size = corpus.bytes.size() + 16, .entryRva = corpus.bytes.size(),
            .peEntryRva = corpus.bytes.size(), .backings = &backing, .backingCount = 1,
            .regions = &region, .regionCount = 1, .imports = imports, .importCount = 2,
            .entry = corpusEntry};
        forge_rt_process *raw = nullptr;
        checked(forge_rt_process_create(FORGE_RT_ABI_VERSION, &raw));
        const std::unique_ptr<forge_rt_process, decltype(&forge_rt_process_destroy)> process(
            raw, forge_rt_process_destroy);
        checked(forge_rt_process_register(raw, &artifact));
        activeCorpus = &corpus;
        forge_rt_process_result result{};
        const auto status = forge_rt_process_run(raw, nullptr, &result);
        activeCorpus = nullptr;
        checked(status);
        require(result.kind == FORGE_RT_RETURNED && result.value == corpus.pairs.size(),
                "managed corpus entry failed");
        checked(forge_rt_process_close(raw));
    }

    struct Row {
        uint64_t start;
        std::vector<uint8_t> bytes;
        uint32_t permissions = FORGE_RT_READ;
    };

    struct Observation {
        forge_rt_status status;
        int32_t result;
        forge_rt_memory_fault fault;
        uint32_t lastError;
    };

    class Session {
      public:
        explicit Session(const std::vector<Row> &storage)
            : instance(nullptr, forge_rt_destroy) {
            for (const auto &row : storage) {
                rows.push_back({row.start, row.bytes.size(), row.bytes.data(), row.permissions,
                                nullptr});
            }
            require(!rows.empty(), "empty image");
            std::ranges::sort(rows, {}, &forge_rt_image_region::start);
            const auto &last = rows.back();
            require(last.size && last.size - 1 <= UINT64_MAX - last.start,
                    "invalid last row");
            const auto finalByte = last.start + last.size - 1;
            require(rows.front().start != 0, "zero image base");
            image = {rows.front().start, finalByte - rows.front().start + 1,
                     rows.data(), rows.size()};
            forge_rt_instance *raw = nullptr;
            checked(forge_rt_create(FORGE_RT_ABI_VERSION, &raw));
            instance.reset(raw);
            checked(forge_rt_thread_create(raw, &thread));
            checked(forge_rt_register_image(raw, &image));
            checked(forge_rt_enter(raw, thread, &image, nullptr, &invocation));
        }

        ~Session() {
            if (invocation) {
                forge_rt_leave(instance.get(), thread, invocation);
            }
            if (thread) {
                forge_rt_thread_destroy(instance.get(), thread);
            }
        }

        Observation compare(uint64_t left, uint64_t right) const {
            checked(forge_rt_set_last_error(instance.get(), thread, errorSentinel));
            Observation out{0, resultSentinel, {11, 12, 13}, 0};
            out.status = forge_rt_msvcrt_strcmp(instance.get(), thread, left, right,
                                               &out.result, &out.fault);
            checked(forge_rt_get_last_error(instance.get(), thread, &out.lastError));
            require(out.lastError == errorSentinel, "fault call changed guest last error");
            return out;
        }

        void finish() {
            checked(forge_rt_leave(instance.get(), thread, invocation));
            invocation = 0;
            checked(forge_rt_detach_image(instance.get(), &image));
            checked(forge_rt_thread_destroy(instance.get(), thread));
            thread = 0;
        }

      private:
        std::vector<forge_rt_image_region> rows;
        forge_rt_image image{};
        std::unique_ptr<forge_rt_instance, decltype(&forge_rt_destroy)> instance;
        forge_rt_thread_token thread = 0;
        forge_rt_invocation_token invocation = 0;
    };

    void caseResult(const char *name, const char *domain, const std::vector<Row> &storage,
                    uint64_t left, uint64_t right, forge_rt_status expected, int32_t order,
                    uint64_t faultAddress = 0, uint32_t reason = 0) {
        Session session(storage);
        const auto out = session.compare(left, right);
        require(out.status == expected, "boundary status mismatch");
        require(out.result == (expected == FORGE_RT_OK ? order : resultSentinel),
                "boundary result mismatch");
        if (expected == FORGE_RT_GUEST_FAULT) {
            require(out.fault.address == faultAddress && out.fault.access == FORGE_RT_READ &&
                        out.fault.reason == reason, "boundary fault detail mismatch");
        }
        session.finish();
        std::cout << "{\"name\":\"" << name << "\",\"domain\":\"" << domain
                  << "\",\"status\":" << out.status << ",\"result\":" << out.result
                  << ",\"fault_address\":" << out.fault.address << ",\"fault_access\":"
                  << out.fault.access << ",\"fault_reason\":" << out.fault.reason
                  << ",\"last_error\":" << out.lastError << "}\n";
    }

    void boundaries() {
        caseResult("nul_at_mapping_end", "valid", {{0x1fff, {0}}, {0x3000, {0}}},
                   0x1fff, 0x3000, FORGE_RT_OK, 0);
        caseResult("prefix_across_distinct_backings", "valid",
                   {{0x1ffe, {'a', 'b'}}, {0x2000, {'c', 0}}, {0x3000, {'a', 'b', 'd', 0}}},
                   0x1ffe, 0x3000, FORGE_RT_OK, -1);
        caseResult("identical_pointer", "valid", {{0x1003, {0x80, 0xff, 0}}},
                   0x1003, 0x1003, FORGE_RT_OK, 0);
        caseResult("unaligned_overlapping_read_only", "valid", {{0x1001, {'a', 'a', 0}}},
                   0x1001, 0x1002, FORGE_RT_OK, 1);
        caseResult("nul_at_uint64_max", "synthetic_guest_valid",
                   {{0x1000, {'a', 0}}, {UINT64_MAX - 1, {'a', 0}}},
                   UINT64_MAX - 1, 0x1000, FORGE_RT_OK, 0);
        caseResult("difference_before_inaccessible_tail", "invalid_C_characterization",
                   {{0x1fff, {'a'}}, {0x3fff, {'b'}}}, 0x1fff, 0x3fff, FORGE_RT_OK, -1);
        caseResult("first_left_fault", "invalid_C_characterization",
                   {{0x1000, {'a'}}}, 0x2000, 0x3000, FORGE_RT_GUEST_FAULT, 0,
                   0x2000, FORGE_RT_FAULT_UNMAPPED);
        caseResult("first_right_fault", "invalid_C_characterization",
                   {{0x1000, {'a'}}}, 0x1000, 0x3000, FORGE_RT_GUEST_FAULT, 0,
                   0x3000, FORGE_RT_FAULT_UNMAPPED);
        caseResult("prefix_then_left_hole", "invalid_C_characterization",
                   {{0x1ffe, {'a', 'b'}}, {0x3000, {'a', 'b', 0}}},
                   0x1ffe, 0x3000, FORGE_RT_GUEST_FAULT, 0, 0x2000, FORGE_RT_FAULT_UNMAPPED);
        caseResult("identical_unterminated_pointer", "invalid_C_characterization",
                   {{0x1ffe, {'a', 'b'}}}, 0x1ffe, 0x1ffe, FORGE_RT_GUEST_FAULT, 0,
                   0x2000, FORGE_RT_FAULT_UNMAPPED);
        caseResult("null_left", "invalid_C_characterization", {{0x1000, {0}}},
                   0, 0x1000, FORGE_RT_GUEST_FAULT, 0, 0, FORGE_RT_FAULT_UNMAPPED);
        caseResult("null_right_after_left_nul", "invalid_C_characterization", {{0x1000, {0}}},
                   0x1000, 0, FORGE_RT_GUEST_FAULT, 0, 0, FORGE_RT_FAULT_UNMAPPED);
        caseResult("address_addition_overflow", "invalid_C_characterization",
                   {{0x1000, {'a', 'b', 0}}, {UINT64_MAX - 1, {'a', 'b'}}},
                   UINT64_MAX - 1, 0x1000, FORGE_RT_GUEST_FAULT, 0,
                   UINT64_MAX - 1, FORGE_RT_FAULT_OVERFLOW);
        caseResult("execute_only_read_denied", "Forge_safety_characterization",
                   {{0x1000, {'a', 0}, FORGE_RT_EXECUTE}, {0x3000, {'b', 0}}},
                   0x1000, 0x3000, FORGE_RT_GUEST_FAULT, 0, 0x1000, FORGE_RT_FAULT_PERMISSION);
    }
} // namespace

int main(int argc, char **argv) {
    try {
        require(argc == 3, "usage: forge_probe corpus.bin result.bin");
        auto corpus = loadCorpus(argv[1]);
        runCorpus(corpus);
        std::ofstream result(argv[2], std::ios::binary);
        result.write(reinterpret_cast<const char *>(corpus.results.data()),
                     static_cast<std::streamsize>(corpus.results.size() * sizeof(int32_t)));
        result.close();
        require(!result.fail(), "cannot write result vector");
        std::cout << "{\"managed_corpus_cases\":" << corpus.results.size()
                  << ",\"guest_errno_changes\":0,\"guest_last_error_changes\":0,"
                  << "\"host_errno_changes\":" << corpus.hostErrnoChanges << "}\n";
        boundaries();
        return 0;
    } catch (const std::exception &error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
