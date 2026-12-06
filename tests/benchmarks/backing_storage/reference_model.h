#ifndef FORGE_TESTS_BACKING_STORAGE_REFERENCE_MODEL_H
#define FORGE_TESTS_BACKING_STORAGE_REFERENCE_MODEL_H

#include "model.h"

#include <array>
#include <cstdint>
#include <map>

namespace forge::research {
    // A deliberately simple reference for the declared profile. It keeps one record per
    // committed guest page with its own byte array, and decides every operation and every
    // access page by page and byte by byte. It shares no allocator, page-run, transaction or
    // resolution code with the candidates, and it has no notion of native storage.
    class ReferenceModel {
      public:
        struct Page {
            uint32_t permissions = 0;
            bool written = false;
            std::array<uint8_t, guestPage> bytes{};
        };

        Outcome reserve(uint64_t base, uint64_t size);
        Outcome commit(uint64_t address, uint64_t size, uint32_t permissions);
        Outcome protect(uint64_t address, uint64_t size, uint32_t permissions);
        Outcome decommit(uint64_t address, uint64_t size);
        Outcome release(uint64_t base);

        Outcome load(uint64_t address, uint32_t width) const;
        Outcome store(uint64_t address, uint32_t width, uint64_t value);
        // Ok with value 1 or 0.
        Outcome written(uint64_t address) const;
        // Ok with the number of bytes from address, at most limit, that the access may touch
        // before the first inaccessible byte. A fault if the first byte is inaccessible.
        Outcome span(uint64_t address, uint32_t access, uint64_t limit) const;

        // Views and borrows, by caller-chosen slot. Capture remembers which allocation and
        // which state generation an accessible address belonged to.
        Outcome capture(uint32_t slot, uint64_t address);
        Outcome validate(uint32_t slot) const;
        Outcome borrow(uint32_t slot);
        // The 8 bytes a borrower sees at its captured address: the current bytes while the page
        // is committed, and the bytes it had when the guest gave the page up afterwards.
        Outcome readBorrow(uint32_t slot) const;
        Outcome endBorrow(uint32_t slot);

        uint8_t byteAt(uint64_t address) const;

        const std::map<uint64_t, Page> &pages() const { return committed; }

        uint64_t reservedBytes() const;

        uint64_t committedBytes() const { return committed.size() * guestPage; }

        uint64_t openBorrows() const;

      private:
        struct Region {
            uint64_t size;
            uint64_t incarnation; // Unique per reservation, never reused.
            uint64_t generation;  // Counts state changes that invalidate views.
            uint64_t borrows;
            bool owed; // A borrower still holds storage for pages decommitted since.
        };

        struct Slot {
            bool captured = false;
            bool borrowed = false;
            bool frozen = false;
            uint64_t address = 0;
            uint64_t incarnation = 0;
            uint64_t generation = 0;
            uint64_t frozenValue = 0;
        };

        std::map<uint64_t, Region>::iterator regionOf(uint64_t address);
        std::map<uint64_t, Region>::const_iterator regionOf(uint64_t address) const;
        std::map<uint64_t, Region>::iterator within(uint64_t address, uint64_t size);
        FaultReason classify(uint64_t address, uint32_t access) const;
        uint64_t rawQword(uint64_t address) const;
        void freeze(uint64_t incarnation, uint64_t firstAddress, uint64_t endAddress);

        std::map<uint64_t, Region> regions; // By base address.
        std::map<uint64_t, Page> committed; // By page address.
        std::map<uint32_t, Slot> slots;
        uint64_t nextIncarnation = 1;
    };
} // namespace forge::research

#endif
