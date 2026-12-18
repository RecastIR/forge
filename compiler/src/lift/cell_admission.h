#pragma once

#include <cstdint>

namespace forge::x86 {
    // Why recovery admitted the one target of a CALL whose register was loaded from a
    // writable local pointer cell. Both bases emit the same comparison of the live 64-bit
    // register with that target before RSP or the return slot changes.
    enum class CellAdmission : uint8_t {
        // Every decoded path from PE entry to the load preserves the cell.
        PrefixProof,
        // The image scan found no instruction, literal or relocation that names the cell.
        // Nothing shows that the cell keeps its initial value. A store through a computed
        // alias can replace it with another legal function pointer. The comparison then
        // raises a control fault where Windows would call the replacement.
        GuardedInitialTarget,
    };

    struct WritableCellCall {
        uint32_t cell;
        CellAdmission basis;
    };
} // namespace forge::x86
