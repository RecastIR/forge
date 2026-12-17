"""Optional Debug corroboration. Read the pinned file. Change only in-memory copies."""

import re
import struct

from arrivals import FORMATS
from startup import BASE, REFS, fp, metadata, recorded, require
from options import reject
from private_input import Layout, checked, inspect
from table_image import fixups, verify

TABLES = {0x3beb: (0x1f278, 119), 0x3d3a: (0x1f454, 42)}
CONSTANTS = {
    0x1b1a0: (8, -1), 0x1b1b0: (8, 0), 0x1c0c0: (4, 2), 0x1c100: (4, -1),
    0x1c0d0: (4, -1), 0x1c0d4: (4, -1), 0x1c0d8: (4, -1), 0x1c0ec: (4, 1),
    0x20848: (1, 0), 0x2a000: (8, 0), 0x2a018: (8, 0), 0x2a048: (8, 0),
}


def check_fields(layout, fields, rows, base):
    require(0 < base < base + 0x8a000 <= 1 << 64, "base wrap")

    def read(at, size):
        offset = layout.file_offset(at)
        require(layout.file_offset(at + size - 1) == offset + size - 1, hex(at))
        return layout.data[offset:offset+size]

    def fixed(at, size):
        require(all(p + 8 <= at or p >= at + size for p in fields), f"unexpected fixup at {at:x}")
        return read(at, size)

    for field, target in REFS.items():
        value = int.from_bytes(read(field, 8), "little")
        require(field in fields and value - BASE + base == base + target, f"pointer {field:x}")
    for at, (size, value) in CONSTANTS.items():
        require(int.from_bytes(fixed(at, size), "little", signed=True) == value, f"initial {at:x}")
    for pc, (start, count) in TABLES.items():
        dests = [int(t, 16) for t in rows[pc]["ordered_targets"].split(",")]
        entries = struct.unpack(f"<{count}i", fixed(start, 4 * count))
        require([start + d for d in entries] == dests, f"switch {pc:x}")
    for index, text in enumerate(FORMATS):
        addr = fp.rip(0x3e64 + 48 * index, rows[0x3e64 + 48 * index])
        require(fixed(addr, len(text) + 1) == text.encode() + b"\0", text)
    for at, count in ((0x1e855, 3), (0x1e864, 4)):
        fmt = b"%02x" * count + b"%n\0"
        require(fixed(at, len(fmt)) == fmt, "scanner format")


def main():
    options, module = metadata()
    rows, _, imports = fp.inventory()
    path, identity, blob = checked("Debug")
    layout = Layout(blob)
    require(blob[:2] == b"MZ" and blob[layout.pe:layout.pe+4] == b"PE\0\0" and
            blob[layout.opt:layout.opt+2] == b"\x0b\x02" and len(layout.sections) == 19 and
            layout.section_table + 19 * 40 <= layout.u32(layout.opt + 60) == 1536 and
            layout.u32(layout.opt + 56) == 0x8a000 and layout.u32(layout.opt + 16) == 0x14d0 and
            struct.unpack_from("<Q", blob, layout.opt + 24)[0] == BASE, "header")
    require(len(imports) == 74 and layout.imported_slots() == {k: v for v, k in imports.items()},
            "import drift")
    fields = fixups(layout)
    require(fields == recorded(module), "DIR64")
    for record, section in zip(module["sections"], layout.sections, strict=True):
        size, start, raw, pos = section
        h = layout.section_header(start)
        require((record["virtual_size"], int(record["rva"], 16), record["raw_size"],
                 record["file_offset"]) == section, "section")
        if start >= 0x2c000:
            continue
        access = {0x1000: 3, 0x1d000: 2, 0x22000: 2, 0x23000: 2}.get(start, 6)
        require(layout.u32(h + 36) >> 29 == access, hex(start))
    require((0x4a40, 0x24000, 0, 0) in layout.sections and
            all(p + 8 <= 0x24000 or p >= 0x28a40 for p in fields), "zero-fill")
    for base in (BASE, BASE + 2**32):
        verify(layout, fields, options, base)
        check_fields(layout, fields, rows, base)
    edits = [*REFS, *CONSTANTS, 0x1f278 + 4 * 115, 0x1f454, 0x1e864, 0x1f09b]
    for at in edits:
        data = bytearray(blob)
        data[layout.file_offset(at)] ^= 1
        reject(check_fields, Layout(data), fields, rows, BASE)
    reject(check_fields, layout, fields, rows, 2**64-0x24000)

    live = inspect("Debug", "objdump", "-d", "--x86-asm-syntax=intel", "--no-show-raw-insn")
    decoded = {int(p, 16) - BASE: " ".join(op.split())
               for p, op in re.findall(r"^([a-f0-9]+):\s+(.+)$", live, re.M)}
    require(all(decoded[p] == row["assembly"] for p, row in rows.items()), "disassembly")
    require((path, identity) == checked("Debug")[:2], "file drift")
    print(len(rows), "instruction texts,", len(fields), "DIR64, two bases,",
          len(edits), "rejected edits and a rejected base")


if __name__ == "__main__":
    main()
