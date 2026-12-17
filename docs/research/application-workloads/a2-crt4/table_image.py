"""Read-only cross-check of pinned Debug bytes against public source and decoded records."""

import re
import struct

from options import BASE, END, SHORT, TABLE, fp, metadata, recorded, reject, relocations
from private_input import Layout, checked, inspect, require


def fixups(layout):
    # Walk every entry, including padding. A dictionary alone loses duplicates.
    start, size = layout.directory(5)
    pos = layout.file_offset(start)
    end = pos + size
    fields = []
    require(size == 252 and layout.file_offset(start + size - 1) == end - 1, "relocation extent")
    while pos < end:
        page, length = struct.unpack_from("<II", layout.data, pos)
        require(not page % 4096 and not length % 4 and 8 <= length <= end - pos, "block bounds")
        for offset in range(pos + 8, pos + length, 2):
            field, = struct.unpack_from("<H", layout.data, offset)
            require(field >> 12 in (0, 10), "relocation type")
            if field >> 12:
                fields.append(page + (field & 4095))
        pos += length
    relocations(fields)
    require(set(fields) == layout.dir64_fields().keys(), "fixup index")
    return fields


def verify(layout, fields, options, base):
    data = layout.data
    require(0 <= base < base + layout.u32(layout.opt + 56) <= 1 << 64, "image overflow")

    def pointer(at):
        raw, = struct.unpack_from("<Q", data, layout.file_offset(at))
        value = raw + (base - BASE if at in fields else 0)
        require(0 <= value < 1 << 64, "pointer wrap")
        return value

    def literal(at, text):
        begin = layout.file_offset(at)
        require(data[begin:begin + len(text) + 1] == text.encode() + b"\0", "literal")

    require(pointer(0x1c030) == base + END and pointer(0x1c1e0) == base + 0x1aa50 and
            pointer(0x21380) == base + 0x27f30, "option, cell and optarg references")
    literal(END, SHORT)
    name = 0x1d000
    for i, item in enumerate(options):
        at = TABLE + 32 * i
        require(pointer(at) == base + name, "name target")
        literal(name, item.name)
        name += len(item.name) + 1
        require(layout.u32(layout.file_offset(at + 8)) == item.needs, "argument kind")
        require(pointer(at + 16) == (base + item.flag if item.flag else 0), "flag target")
        require(layout.u32(layout.file_offset(at + 24)) == item.value, "option value")
    last = layout.file_offset(END - 32)
    require(name <= TABLE and data[last:last + 32] == bytes(32), "table sentinel")


def cross_check():
    options, module = metadata()
    path, before, data = checked("Debug")
    layout = Layout(data)
    require(struct.unpack_from("<Q", data, layout.opt + 24)[0] == BASE, "preferred image base")
    fields = fixups(layout)
    require(fields == recorded(module), "private vs recorded DIR64 sequence")
    for section, (size, rva, raw, offset) in zip(module["sections"], layout.sections, strict=True):
        if section["name"] not in (".data", ".rdata", ".bss"):
            continue
        hd = layout.section_header(rva)
        require((int(section["rva"], 16), section["virtual_size"], section["raw_size"], section["file_offset"])
                == (rva, size, raw, offset), "section extent")
        require(data[hd:hd + 8].rstrip(b"\0").decode() == section["name"] and
                layout.u32(hd + 36) >> 29 == (2 if section["name"] == ".rdata" else 6), "permissions")
    for base in (BASE, BASE + (1 << 32)):
        verify(layout, fields, options, base)
    for rva in (TABLE, TABLE + 8, TABLE + 16, TABLE + 24, TABLE + 15 * 32 + 16,
                END - 32, 0x1d000, END, 0x1c030, 0x1c1e0, 0x21380):
        changed = bytearray(data)
        changed[layout.file_offset(rva)] ^= 1
        reject(verify, Layout(changed), fields, options, BASE)
    reject(verify, layout, fields, options, (1 << 64) - 0x24000)

    rows, ends, _ = fp.inventory()
    live = inspect("Debug", "objdump", "-d", "--x86-asm-syntax=intel", "--no-show-raw-insn")
    decoded = {int(pc, 16) - BASE: " ".join(op.split())
               for pc, op in re.findall(r"^([a-f0-9]+):\s+(.+)$", live, re.M)}
    wanted = {pc for pc in rows if 0x3b7e <= pc < ends[0x3b7e]}
    for fn in fp.BODIES:
        wanted.update(fp.body(fn, ends[fn], rows)[0])
    wanted.update((0x1b0c0, 0x1b0d0, 0x1b0e0, 0x1aff8))
    require(len(wanted) == 1243 and all(decoded[pc] == rows[pc]["assembly"] for pc in wanted),
            "live disassembly vs archived decoding")
    require(checked("Debug")[:2] == (path, before), "input identity")
    print("99 DIR64, 28 table fields, 2 bases, 12 rejected edits/bases, 1243 instruction texts")


if __name__ == "__main__":
    cross_check()
