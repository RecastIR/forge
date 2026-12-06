#include "page_runs.h"

#include <algorithm>

namespace forge::research {
    std::vector<PageRuns::Run>::iterator PageRuns::firstEndingAfter(uint64_t page) {
        return std::upper_bound(runs.begin(), runs.end(), page,
                                [](uint64_t value, const Run &run) { return value < run.end(); });
    }

    std::vector<PageRuns::Run>::const_iterator PageRuns::firstEndingAfter(uint64_t page) const {
        return std::upper_bound(runs.begin(), runs.end(), page,
                                [](uint64_t value, const Run &run) { return value < run.end(); });
    }

    void PageRuns::erase(uint64_t first, uint64_t count) {
        const uint64_t end = first + count;
        auto run = firstEndingAfter(first);

        if (run == runs.end() || run->first >= end) {
            return;
        }

        if (run->first < first) {
            const uint64_t runEnd = run->end();
            run->count = first - run->first;

            // The erased range lies strictly inside one run, which splits in two.
            if (runEnd > end) {
                runs.insert(run + 1, Run{end, runEnd - end, run->value});
                return;
            }

            ++run;
        }

        auto last = run;

        while (last != runs.end() && last->end() <= end) {
            ++last;
        }

        run = runs.erase(run, last);

        if (run != runs.end() && run->first < end) {
            run->count = run->end() - end;
            run->first = end;
        }
    }

    void PageRuns::assign(uint64_t first, uint64_t count, uint32_t value) {
        if (count == 0) {
            return;
        }

        erase(first, count);
        auto next = firstEndingAfter(first);
        const bool joinsNext =
            next != runs.end() && next->first == first + count && next->value == value;
        const bool joinsPrevious =
            next != runs.begin() && (next - 1)->end() == first && (next - 1)->value == value;

        if (joinsPrevious && joinsNext) {
            (next - 1)->count += count + next->count;
            runs.erase(next);
        } else if (joinsPrevious) {
            (next - 1)->count += count;
        } else if (joinsNext) {
            next->first = first;
            next->count += count;
        } else {
            runs.insert(next, Run{first, count, value});
        }
    }

    const PageRuns::Run *PageRuns::find(uint64_t page) const {
        const auto run = firstEndingAfter(page);

        if (run == runs.end() || run->first > page) {
            return nullptr;
        }

        return &*run;
    }

    bool PageRuns::covers(uint64_t first, uint64_t count) const {
        return absent(first, count).empty();
    }

    bool PageRuns::uniform(uint64_t first, uint64_t count, uint32_t value) const {
        const uint64_t end = first + count;

        for (auto run = firstEndingAfter(first); run != runs.end() && run->first < end; ++run) {
            if (run->value != value) {
                return false;
            }
        }

        return true;
    }

    bool PageRuns::intersects(uint64_t first, uint64_t count) const {
        const auto run = firstEndingAfter(first);
        return run != runs.end() && run->first < first + count;
    }

    std::vector<PageRun> PageRuns::present(uint64_t first, uint64_t count) const {
        const uint64_t end = first + count;
        std::vector<PageRun> result;

        for (auto run = firstEndingAfter(first); run != runs.end() && run->first < end; ++run) {
            const uint64_t from = std::max(run->first, first);
            const uint64_t to = std::min(run->end(), end);

            if (!result.empty() && result.back().first + result.back().count == from) {
                result.back().count += to - from;
            } else {
                result.push_back({from, to - from});
            }
        }

        return result;
    }

    std::vector<PageRun> PageRuns::absent(uint64_t first, uint64_t count) const {
        const uint64_t end = first + count;
        std::vector<PageRun> result;
        uint64_t cursor = first;

        for (auto run = firstEndingAfter(first); run != runs.end() && run->first < end; ++run) {
            if (run->first > cursor) {
                result.push_back({cursor, run->first - cursor});
            }

            cursor = std::max(cursor, run->end());
        }

        if (cursor < end) {
            result.push_back({cursor, end - cursor});
        }

        return result;
    }

    uint64_t PageRuns::pages() const {
        uint64_t total = 0;

        for (const Run &run : runs) {
            total += run.count;
        }

        return total;
    }
} // namespace forge::research
