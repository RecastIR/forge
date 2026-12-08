"""Identify the exact build of a Windows module, from memory or from a file.

A module-relative location such as `ntdll.dll+0xa3ec4` names an instruction only
in the build it was captured from. The minimum identity that makes such a location
resolvable is:

- `machine`, `timestamp` and `size_of_image` from the COFF and optional headers:
  the symbol-store key for the binary itself;
- `codeview.guid`, `codeview.age` and `codeview.pdb` from the RSDS debug record:
  the symbol-store key for the matching PDB.

Both are read from the image headers, so the lifecycle observer can read them from
the mapped module (the image the location is relative to) and the symbolizer can
read them from a candidate file. A file digest or version resource would identify
the file on disk, which can differ from the mapped image, so neither is used to
match. The host's Windows build is recorded beside these as context only.

Every offset and length comes from untrusted input and is bounds-checked; a
malformed or truncated image raises `Malformed`.
"""
from pathlib import Path
import re
import struct

LOCATION = re.compile(r"^([A-Za-z0-9_.-]+\.(?:dll|exe))\+0x([0-9a-fA-F]+)$")
HEADER_LIMIT = 0x10000
MAX_SECTIONS = 96
DEBUG_ENTRY = 28
MAX_DEBUG_ENTRIES = 16
DEBUG_TYPE_CODEVIEW = 2
CODEVIEW_LIMIT = 4 + 16 + 4 + 260
MACHINES = {0x14C: "x86", 0x8664: "x64", 0xAA64: "arm64"}


class Malformed(ValueError):
    """The bytes are not a well-formed image of the expected kind."""


def parse_location(value):
    """Split `module+0xoffset` into (lowercase module name, offset), or None."""
    match = LOCATION.match(value) if isinstance(value, str) else None
    return (match.group(1).lower(), int(match.group(2), 16)) if match else None


def unpack(layout, data, offset, what):
    size = struct.calcsize(layout)
    if offset < 0 or offset + size > len(data):
        raise Malformed(f"{what} lies outside the available bytes")
    return struct.unpack_from(layout, data, offset)


def parse_headers(header):
    """Parse the DOS, COFF, optional and section headers from the first bytes of an image."""
    if header[:2] != b"MZ":
        raise Malformed("missing MZ signature")
    lfanew, = unpack("<I", header, 0x3C, "e_lfanew")
    if lfanew < 0x40 or lfanew > HEADER_LIMIT - 24:
        raise Malformed(f"e_lfanew {lfanew:#x} out of range")
    if header[lfanew:lfanew + 4] != b"PE\0\0":
        raise Malformed("missing PE signature")
    machine, sections, timestamp, _, _, optional_size, _ = unpack("<HHIIIHH", header, lfanew + 4, "COFF header")
    if sections > MAX_SECTIONS:
        raise Malformed(f"{sections} sections exceed the limit")
    optional = lfanew + 24
    magic, = unpack("<H", header, optional, "optional header")
    if magic == 0x20B:
        directories = optional + 112
        count_at = optional + 108
    elif magic == 0x10B:
        directories = optional + 96
        count_at = optional + 92
    else:
        raise Malformed(f"unknown optional-header magic {magic:#x}")
    if directories > optional + optional_size:
        raise Malformed("optional header too small for its data directories")
    size_of_image, size_of_headers = unpack("<II", header, optional + 56, "image sizes")
    directory_count, = unpack("<I", header, count_at, "data directory count")
    debug = (0, 0)
    if directory_count > 6 and directories + 7 * 8 <= optional + optional_size:
        debug = unpack("<II", header, directories + 6 * 8, "debug directory")
    table = optional + optional_size
    section_table = []
    for index in range(sections):
        _, virtual_size, address, raw_size, raw_pointer = unpack("<8sIIII", header, table + index * 40, "section")
        section_table.append((address, max(virtual_size, raw_size), raw_size, raw_pointer))
    return {"machine": machine, "timestamp": timestamp, "size_of_image": size_of_image,
            "size_of_headers": size_of_headers, "debug": debug, "sections": section_table}


def codeview(read, debug, size_of_image):
    """Find the RSDS record through the debug directory; None when the image has none."""
    address, size = debug
    if not address or not size:
        return None
    if size % DEBUG_ENTRY or size // DEBUG_ENTRY > MAX_DEBUG_ENTRIES or address + size > size_of_image:
        raise Malformed("debug directory has an invalid size")
    entries = read(address, size)
    for index in range(size // DEBUG_ENTRY):
        entry_type, data_size, data_address = unpack("<III", entries, index * DEBUG_ENTRY + 12, "debug entry")
        if entry_type != DEBUG_TYPE_CODEVIEW:
            continue
        if not data_address or data_size < 25 or data_size > CODEVIEW_LIMIT or data_address + data_size > size_of_image:
            raise Malformed("CodeView record has an invalid location")
        data = read(data_address, data_size)
        if data[:4] != b"RSDS":
            return None  # An older CodeView format has no GUID: not a symbol-store identity.
        first, second, third = unpack("<IHH", data, 4, "CodeView GUID")
        tail = data[12:20]
        age, = unpack("<I", data, 20, "CodeView age")
        name, terminator, _ = data[24:].partition(b"\0")
        if not terminator:
            raise Malformed("CodeView PDB name is not terminated")
        guid = f"{first:08X}-{second:04X}-{third:04X}-{tail[:2].hex().upper()}-{tail[2:].hex().upper()}"
        return {"guid": guid, "age": age, "pdb": name.decode("utf-8", "replace")}
    return None


def identity(name, read_header, read):
    """Build the identity from a header reader and an RVA reader."""
    headers = parse_headers(read_header())
    return {"name": name.lower(), "machine": MACHINES.get(headers["machine"], f"{headers['machine']:#06x}"),
            "timestamp": headers["timestamp"], "size_of_image": headers["size_of_image"],
            "codeview": codeview(read, headers["debug"], headers["size_of_image"])}


def from_memory(name, read):
    """Identify a mapped module; `read(rva, size)` returns exactly that many bytes or raises."""
    return identity(name, lambda: read(0, 0x1000), read)


def from_file(path, name=None):
    """Identify a module file, mapping RVAs through its section table."""
    data = Path(path).read_bytes()
    headers = parse_headers(data[:HEADER_LIMIT])

    def read(address, size):
        if address + size <= headers["size_of_headers"]:
            offset = address
        else:
            for start, span, raw_size, raw_pointer in headers["sections"]:
                if start <= address and address + size <= start + min(span, raw_size):
                    offset = raw_pointer + address - start
                    break
            else:
                raise Malformed(f"RVA {address:#x} is not backed by the file")
        if offset + size > len(data):
            raise Malformed(f"RVA {address:#x} lies beyond the end of the file")
        return data[offset:offset + size]

    return identity(name or Path(path).name, lambda: data[:HEADER_LIMIT], read)


def key(module):
    """The comparable build identity, or None when the identity cannot select a build."""
    if not isinstance(module, dict) or not isinstance(module.get("codeview"), dict):
        return None
    cv = module["codeview"]
    return (module["name"].lower(), module["machine"], module["timestamp"], module["size_of_image"],
            cv["guid"], cv["age"])
