#ifndef FORGE_TESTS_BACKING_STORAGE_PAGE_RUNS_H
#define FORGE_TESTS_BACKING_STORAGE_PAGE_RUNS_H

#include "model.h"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

namespace forge::research {
    // A sparse map from guest pages to a small value, stored as sorted, disjoint runs. Adjacent
    // runs with equal values are merged, so the size follows the number of state changes and
    // never the number of pages. The candidates share it. The reference model does not use it.
    class PageRuns {
      public:
        struct Run {
            uint64_t first;
            uint64_t count;
            uint32_t value;

            uint64_t end() const { return first + count; }
        };

        // Room for the runs that `updates` assign or erase calls can add. After it those calls
        // cannot throw, which lets a caller acquire resources between the two steps.
        void reserveForUpdates(size_t updates) { reserveExtra(runs, 2 * updates); }

        void assign(uint64_t first, uint64_t count, uint32_t value);
        void erase(uint64_t first, uint64_t count);

        void clear() { runs.clear(); }

        // The run containing page, or null.
        const Run *find(uint64_t page) const;
        // Whether every page of [first, first + count) is present.
        bool covers(uint64_t first, uint64_t count) const;
        // Whether every present page of [first, first + count) has this value.
        bool uniform(uint64_t first, uint64_t count, uint32_t value) const;
        // Whether any page of [first, first + count) is present.
        bool intersects(uint64_t first, uint64_t count) const;
        // The parts of [first, first + count) that are present, and the parts that are absent.
        std::vector<PageRun> present(uint64_t first, uint64_t count) const;
        std::vector<PageRun> absent(uint64_t first, uint64_t count) const;
        // Calls visit once for each part that present would return, in the same order. It
        // allocates nothing, so a transaction can use it after it has begun to change state.
        template <typename Visit>
        void forEachPresent(uint64_t first, uint64_t count, Visit &&visit) const;

        std::span<const Run> all() const { return runs; }

        uint64_t pages() const;

        uint64_t metadataBytes() const { return runs.capacity() * sizeof(Run); }

      private:
        // The first run that ends after page.
        std::vector<Run>::iterator firstEndingAfter(uint64_t page);
        std::vector<Run>::const_iterator firstEndingAfter(uint64_t page) const;

        std::vector<Run> runs;
    };

    // Runs with different values can touch, so adjacent pieces are merged before visiting.
    template <typename Visit>
    void PageRuns::forEachPresent(uint64_t first, uint64_t count, Visit &&visit) const {
        const uint64_t end = first + count;
        PageRun pending{first, 0};

        for (auto run = firstEndingAfter(first); run != runs.end() && run->first < end; ++run) {
            const uint64_t from = std::max(run->first, first);
            const uint64_t to = std::min(run->end(), end);

            if (pending.count != 0 && pending.first + pending.count == from) {
                pending.count += to - from;
                continue;
            }

            if (pending.count != 0) {
                visit(pending);
            }

            pending = {from, to - from};
        }

        if (pending.count != 0) {
            visit(pending);
        }
    }
} // namespace forge::research

#endif
