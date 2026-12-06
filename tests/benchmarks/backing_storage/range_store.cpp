#include "range_store.h"

#include <algorithm>

namespace forge::research {
    RangeStore::RangeStore(Host &host, RangeKind kind, Reclaim reclaim, std::string name,
                           Defect defect)
        : host(host), kind(kind), reclaim(reclaim), label(std::move(name)), defect(defect),
          pagesPerHostPage(host.pageSize() / guestPage) {
        if (host.pageSize() % guestPage != 0) {
            throw std::invalid_argument("host page is not a multiple of the guest page");
        }

        if (!mapped() && reclaim != Reclaim::Retain) {
            throw std::invalid_argument("host advice applies to mapped ranges only");
        }
    }

    RangeStore::~RangeStore() {
        for (Unit &unit : units.all()) {
            dispose(unit);
        }
    }

    // A mapping starts on a host page, and its origin is the guest page at that boundary. The
    // ordinary allocations promise only the allocator's fundamental alignment.
    uint64_t RangeStore::congruence() const { return mapped() ? host.pageSize() : 16; }

    uint8_t *RangeStore::bytesAt(const Unit &unit, uint64_t page) const noexcept {
        return unit.base + (page - unit.originPage) * guestPage;
    }

    bool RangeStore::acquire(Unit &unit) {
        if (kind == RangeKind::Vector) {
            if (!host.admit()) {
                return false;
            }

            try {
                unit.storage.assign(unit.bytes, 0);
            } catch (...) {
                host.disown();
                throw;
            }

            unit.base = unit.storage.data();
            return true;
        }

        unit.base = kind == RangeKind::Zeroed ? host.allocateZeroed(unit.bytes)
                                              : host.map(unit.bytes, kind == RangeKind::Mapped);
        return unit.base != nullptr;
    }

    void RangeStore::dispose(Unit &unit) noexcept {
        for (const PageRuns::Run &run : unit.stale.all()) {
            host.revive(bytesAt(unit, run.first), run.count * guestPage);
        }

        if (kind == RangeKind::Vector) {
            std::vector<uint8_t>().swap(unit.storage);
            host.disown();
        } else if (kind == RangeKind::Zeroed) {
            host.release(unit.base);
        } else {
            host.unmap(unit.base, unit.bytes);
        }

        unit.base = nullptr;
    }

    bool RangeStore::reserve(uint64_t backing, uint64_t firstPage, uint64_t pages) {
        Unit unit{backing, firstPage, pages * guestPage, nullptr, {}, {}, {}, {}};

        if (mapped()) {
            const uint64_t endPage = firstPage + pages;
            const uint64_t lastHostEnd =
                (endPage + pagesPerHostPage - 1) / pagesPerHostPage * pagesPerHostPage;
            unit.originPage = firstPage / pagesPerHostPage * pagesPerHostPage;
            unit.bytes = (lastHostEnd - unit.originPage) * guestPage;
        }

        if (!acquire(unit)) {
            return false;
        }

        try {
            units.add(std::move(unit));
        } catch (...) {
            dispose(unit);
            throw;
        }

        return true;
    }

    void RangeStore::appendIdleHostPages(const PageRuns &backed, std::span<const PageRun> runs,
                                         std::vector<PageRun> &idle) const {
        for (const PageRun &run : runs) {
            const uint64_t lastHost = (run.first + run.count - 1) / pagesPerHostPage;

            for (uint64_t hostPage = run.first / pagesPerHostPage; hostPage <= lastHost;
                 ++hostPage) {
                const bool listed =
                    !idle.empty() && idle.back().first + idle.back().count > hostPage;

                if (listed || backed.intersects(hostPage * pagesPerHostPage, pagesPerHostPage)) {
                    continue;
                }

                if (!idle.empty() && idle.back().first + idle.back().count == hostPage) {
                    ++idle.back().count;
                } else {
                    idle.push_back({hostPage, 1});
                }
            }
        }
    }

    bool RangeStore::enable(const Unit &unit, const std::vector<PageRun> &hostRuns) noexcept {
        for (size_t index = 0; index < hostRuns.size(); ++index) {
            const PageRun &run = hostRuns[index];
            uint8_t *bytes = bytesAt(unit, run.first * pagesPerHostPage);

            if (host.enable(bytes, run.count * host.pageSize())) {
                continue;
            }

            // Take back the access this operation already granted.
            for (size_t undone = 0; undone < index; ++undone) {
                const PageRun &earlier = hostRuns[undone];
                host.disable(bytesAt(unit, earlier.first * pagesPerHostPage),
                             earlier.count * host.pageSize());
            }

            return false;
        }

        return true;
    }

    // Back one run. Pages that held contents before are zeroed, because neither a retained
    // host page nor host advice promises zeros. It runs after commit has begun to change host
    // access and earlier runs, so it must not fail: the traversals allocate nothing and the
    // updates stay within the capacity commit reserved.
    void RangeStore::refill(Unit &unit, const PageRun &run) noexcept {
        const uint64_t firstHost = run.first / pagesPerHostPage;
        const uint64_t hostCount = (run.first + run.count - 1) / pagesPerHostPage - firstHost + 1;

        if (reclaim == Reclaim::FreeReusable) {
            unit.advised.forEachPresent(firstHost, hostCount, [&](const PageRun &advised) {
                host.reuse(bytesAt(unit, advised.first * pagesPerHostPage),
                           advised.count * host.pageSize());
            });
        }

        unit.advised.erase(firstHost, hostCount);

        unit.stale.forEachPresent(run.first, run.count, [&](const PageRun &stale) {
            uint8_t *bytes = bytesAt(unit, stale.first);
            host.revive(bytes, stale.count * guestPage);

            if (defect != Defect::SkipRecommitZero) {
                host.zero(bytes, stale.count * guestPage);
            }
        });

        unit.stale.erase(run.first, run.count);
        unit.backed.assign(run.first, run.count, 1);
    }

    bool RangeStore::commit(uint64_t backing, std::span<const PageRun> runs) {
        Unit &unit = units.require(backing);

        // Prepare. Every allocation the commit makes happens here, before anything changes, so
        // a failure leaves the store as it was. Each run makes one update to each record.
        unit.backed.reserveForUpdates(runs.size());
        unit.stale.reserveForUpdates(runs.size());
        unit.advised.reserveForUpdates(runs.size());
        std::vector<PageRun> idle;

        if (kind == RangeKind::Managed) {
            appendIdleHostPages(unit.backed, runs, idle);
        }

        // Acquire. Only the managed kind acquires anything: access to host pages that served
        // nothing. A refusal takes back what this call granted.
        if (!enable(unit, idle)) {
            return false;
        }

        // Publish. refill cannot fail, so every run is backed once acquisition succeeds.
        for (const PageRun &run : runs) {
            refill(unit, run);
        }

        return true;
    }

    void RangeStore::decommit(uint64_t backing, std::span<const PageRun> runs) {
        Unit &unit = units.require(backing);
        // Host pages are advised or lose access only when they are wholly idle, and only some
        // configurations do either. The others have no use for the idle set.
        const bool reclaims =
            mapped() && (reclaim != Reclaim::Retain || kind == RangeKind::Managed);
        std::vector<PageRun> idle;

        // Sized before any change, so the changes below cannot fail part way.
        unit.backed.reserveForUpdates(runs.size());
        unit.stale.reserveForUpdates(runs.size());

        if (reclaims) {
            idle.reserve(runs.size());
            unit.advised.reserveForUpdates(runs.size());
        }

        for (const PageRun &run : runs) {
            unit.backed.erase(run.first, run.count);
            unit.stale.assign(run.first, run.count, 1);
            host.retire(bytesAt(unit, run.first), run.count * guestPage);
        }

        if (reclaims) {
            const PageRuns nothing;
            const bool ignoreNeighbors = defect == Defect::AdviseSharedHostPage;
            appendIdleHostPages(ignoreNeighbors ? nothing : unit.backed, runs, idle);
        }

        for (const PageRun &hostRun : idle) {
            uint8_t *bytes = bytesAt(unit, hostRun.first * pagesPerHostPage);
            const uint64_t size = hostRun.count * host.pageSize();

            if (reclaim != Reclaim::Retain) {
                host.advise(bytes, size, reclaim);
                unit.advised.assign(hostRun.first, hostRun.count, 1);
            }

            if (kind == RangeKind::Managed) {
                host.disable(bytes, size);
            }
        }
    }

    void RangeStore::release(uint64_t backing) noexcept {
        Unit *unit = units.find(backing);

        if (unit == nullptr) {
            return;
        }

        dispose(*unit);
        units.erase(backing);
    }

    Placement RangeStore::locate(uint64_t backing, uint64_t page) const noexcept {
        const Unit *unit = units.find(backing);

        if (unit == nullptr) {
            return {};
        }

        const uint64_t endPage = unit->originPage + unit->bytes / guestPage;
        return {bytesAt(*unit, page), endPage - page};
    }

    uint8_t *RangeStore::peek(uint64_t backing, uint64_t page) const noexcept {
        const Unit *unit = units.find(backing);
        return unit == nullptr ? nullptr : bytesAt(*unit, page);
    }

    Accounting RangeStore::accounting() const {
        Accounting result;
        result.units = units.all().size();
        result.metadataBytes = units.metadataBytes();

        for (const Unit &unit : units.all()) {
            uint64_t servingHostPages = 0;
            uint64_t lastHost = UINT64_MAX;
            uint64_t advisedStale = 0;

            for (const PageRuns::Run &run : unit.backed.all()) {
                const uint64_t firstHost = std::max(run.first / pagesPerHostPage,
                                                    lastHost == UINT64_MAX ? 0 : lastHost + 1);
                lastHost = (run.end() - 1) / pagesPerHostPage;
                servingHostPages += lastHost >= firstHost ? lastHost - firstHost + 1 : 0;
            }

            for (const PageRuns::Run &run : unit.advised.all()) {
                const auto stale =
                    unit.stale.present(run.first * pagesPerHostPage, run.count * pagesPerHostPage);

                for (const PageRun &piece : stale) {
                    advisedStale += piece.count;
                }
            }

            // A mapping holds address space for the whole reservation, but only host pages that
            // serve a committed page can hold contents without the store acting again.
            result.virtualBytes += unit.bytes;
            result.capacityBytes += mapped() ? servingHostPages * host.pageSize() : unit.bytes;
            result.backedBytes += unit.backed.pages() * guestPage;
            result.claimedBytes += unit.backed.pages() * guestPage;
            result.retainedBytes += (unit.stale.pages() - advisedStale) * guestPage;
            result.metadataBytes += unit.backed.metadataBytes() + unit.stale.metadataBytes() +
                                    unit.advised.metadataBytes();
        }

        return result;
    }

    uint64_t RangeStore::inconsistencies() const {
        uint64_t pages = 0;

        for (const Unit &unit : units.all()) {
            for (const PageRuns::Run &run : unit.advised.all()) {
                const auto served =
                    unit.backed.present(run.first * pagesPerHostPage, run.count * pagesPerHostPage);

                for (const PageRun &piece : served) {
                    pages += piece.count;
                }
            }
        }

        return pages;
    }
} // namespace forge::research
