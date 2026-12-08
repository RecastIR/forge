"""Bounded HOST.0 object decoding and historical LLVM 19 fixture contracts.

The contracts below describe the two retained specimens, not future compiler
output. Decoding is independent of LLVM, the receipt and artifact digests.
``legacy_observation`` alone projects the original producer's smaller schema.
The richer relationships are observations made by the current replay validator.

Format constants follow llvmorg-19.1.7 llvm/BinaryFormat/{COFF,MachO}.h.
Only ordinary AMD64 COFF and ARM64 Mach-O structures exercised here are
supported; this is neither a general object reader nor a machine-code verifier.
"""

import struct


COFF_RELOCATIONS = {
    1: ("IMAGE_REL_AMD64_ADDR64", 8, False, False),
    3: ("IMAGE_REL_AMD64_ADDR32NB", 4, False, True),
    4: ("IMAGE_REL_AMD64_REL32", 4, True, False),
}
MACHO_RELOCATIONS = {
    0: "ARM64_RELOC_UNSIGNED",
    1: "ARM64_RELOC_SUBTRACTOR",
    2: "ARM64_RELOC_BRANCH26",
    3: "ARM64_RELOC_PAGE21",
    4: "ARM64_RELOC_PAGEOFF12",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bounded(raw, offset, size, label):
    require(0 <= offset <= len(raw) and 0 <= size <= len(raw) - offset,
            f"invalid {label} byte range")
    return raw[offset:offset + size]


def fixed_name(raw, offset, width):
    return bounded(raw, offset, width, "fixed name").split(b"\0", 1)[0].decode("ascii")


def string_name(raw, offset, limit):
    require(0 <= offset < limit <= len(raw), "invalid string-table offset")
    end = raw.find(b"\0", offset, limit)
    require(end >= 0, "unterminated string-table name")
    return raw[offset:end].decode("ascii")


def disjoint(ranges, label):
    ordered = sorted((start, start + size, name) for start, size, name in ranges if size)
    for first, second in zip(ordered, ordered[1:]):
        require(first[1] <= second[0], f"overlapping {label}: {first[2]} / {second[2]}")


def _coff_sections(raw, count, strings, string_size, ranges):
    sections = []
    for index in range(count):
        offset = 20 + 40 * index
        name = fixed_name(raw, offset, 8)
        if name.startswith("/"):
            require(name[1:].isdigit(), "unsupported COFF long-section name")
            displacement = int(name[1:])
            require(4 <= displacement < string_size, "invalid COFF long-section offset")
            name = string_name(raw, strings + displacement, strings + string_size)
        virtual_size, address, size, contents, relocations, lines, count_reloc, count_lines, flags = \
            struct.unpack_from("<6I2HI", raw, offset + 8)
        require(virtual_size == address == lines == count_lines == 0,
                "unsupported COFF virtual section or line-number data")
        require(not flags & 0x01000000 and count_reloc < 128, "unsupported COFF relocation overflow")
        data = bounded(raw, contents, size, "COFF section contents")
        bounded(raw, relocations, count_reloc * 10, "COFF relocations")
        ranges.extend(((contents, size, name), (relocations, count_reloc * 10, name + " relocations")))
        sections.append({"index": index + 1, "name": name, "size": size, "flags": flags,
                         "file_offset": contents, "relocation_offset": relocations,
                         "relocation_count": count_reloc, "contents_hex": data.hex(), "relocations": []})
    return sections


def _coff_symbols(raw, symbol_offset, symbol_count, strings, string_size, sections):
    symbols = []
    index = 0
    while index < symbol_count:
        require(len(symbols) < 128, "unexpectedly many COFF symbols")
        offset = symbol_offset + index * 18
        name, value, section_index, symbol_type, storage, auxiliary = struct.unpack_from("<8sIhHBB", raw, offset)
        if name[:4] == b"\0" * 4:
            displacement = struct.unpack_from("<I", name, 4)[0]
            require(4 <= displacement < string_size, "invalid COFF long-symbol offset")
            name = string_name(raw, strings + displacement, strings + string_size)
        else:
            name = name.split(b"\0", 1)[0].decode("ascii")
        require(name and index + 1 + auxiliary <= symbol_count, "invalid COFF symbol or auxiliary range")
        require(symbol_type in (0, 0x20) and storage in (2, 3, 103), "unsupported COFF symbol classification")
        section = None
        if section_index > 0:
            require(section_index <= len(sections), "invalid COFF symbol section")
            section = sections[section_index - 1]
            require(value < section["size"] or (value == 0 and section["size"] == 0),
                    "COFF symbol outside its section")
            definition = "defined"
        elif section_index == 0:
            require(value == 0 and storage == 2 and auxiliary == 0, "unsupported COFF common or local undefined symbol")
            definition = "undefined"
        else:
            require(section_index in (-1, -2), "unsupported COFF special symbol section")
            definition = "absolute" if section_index == -1 else "debug"

        symbol = {"index": index, "name": name, "definition": definition, "section_index": section_index,
                  "section_name": section["name"] if section else None, "value": value,
                  "type": symbol_type, "storage_class": storage, "external_linkage": storage == 2,
                  "auxiliary_count": auxiliary}
        if storage == 103:
            require(section_index == -2 and symbol_type == value == 0 and auxiliary == 1,
                    "unsupported COFF file symbol")
            symbol["classification"] = "file"
            symbol["source_file"] = fixed_name(raw, offset + 18, 18)
        elif storage == 3 and auxiliary:
            require(auxiliary == 1 and section is not None and symbol_type == value == 0,
                    "unsupported COFF auxiliary symbol")
            length, relocations, lines, checksum, number, selection, reserved, high_number = \
                struct.unpack_from("<IHHIHBBH", raw, offset + 18)
            require(name == section["name"] and length == section["size"]
                    and relocations == section["relocation_count"] and lines == 0
                    and number == section_index and selection == reserved == high_number == 0,
                    "contradictory or unsupported COFF section definition")
            symbol["classification"] = "section"
            symbol["section_definition"] = {"length": length, "relocations": relocations,
                                             "section_number": number, "selection": selection,
                                             "checksum": checksum}
        else:
            require(auxiliary == 0 and storage != 103, "unsupported COFF auxiliary symbol")
            symbol["classification"] = "function" if symbol_type == 0x20 else "ordinary"
        symbols.append(symbol)
        index += 1 + auxiliary
    return symbols


def decode_coff(raw):
    bounded(raw, 0, 20, "COFF header")
    machine, count, _, symbol_offset, symbol_count, optional, characteristics = struct.unpack_from("<HHIIIHH", raw)
    require(machine == 0x8664 and optional == 0 and characteristics == 0,
            "not a supported ordinary Windows x64 COFF object")
    require(0 < count < 128 and 0 < symbol_count < 512, "invalid COFF section/symbol count")
    header_size = 20 + count * 40
    bounded(raw, 0, header_size, "COFF section table")
    bounded(raw, symbol_offset, 18 * symbol_count + 4, "COFF symbols")
    strings = symbol_offset + 18 * symbol_count
    string_size = struct.unpack_from("<I", raw, strings)[0]
    require(string_size >= 4, "truncated COFF string table")
    bounded(raw, strings, string_size, "COFF string table")
    ranges = [(0, header_size, "headers"), (symbol_offset, 18 * symbol_count + string_size, "symbols/strings")]
    sections = _coff_sections(raw, count, strings, string_size, ranges)
    disjoint(ranges, "COFF storage")
    symbols = _coff_symbols(raw, symbol_offset, symbol_count, strings, string_size, sections)
    primary = {symbol["index"]: symbol for symbol in symbols}

    for section in sections:
        for index in range(section["relocation_count"]):
            position, symbol_index, kind = struct.unpack_from("<IIH", raw, section["relocation_offset"] + index * 10)
            require(symbol_index in primary, "invalid or auxiliary COFF relocation symbol")
            require(kind in COFF_RELOCATIONS, "unsupported COFF relocation type")
            name, width, pc_relative, image_base_relative = COFF_RELOCATIONS[kind]
            require(position <= section["size"] and width <= section["size"] - position,
                    "COFF relocation field exceeds section")
            target = primary[symbol_index]
            require(target["definition"] in ("defined", "undefined"), "unsupported COFF relocation target")
            addend = int.from_bytes(raw[section["file_offset"] + position:section["file_offset"] + position + width],
                                    "little", signed=pc_relative)
            section["relocations"].append({
                "index": index, "section_index": section["index"], "section_name": section["name"],
                "offset": position, "type": kind, "type_name": name, "width": width,
                "pc_relative": pc_relative, "image_base_relative": image_base_relative,
                "reference_kind": "section-symbol" if target["classification"] == "section" else "symbol",
                "target_index": symbol_index, "target_name": target["name"],
                "target_section_index": target["section_index"], "target_section_name": target["section_name"],
                "target_definition": target["definition"], "target_value": target["value"],
                "target_external_linkage": target["external_linkage"], "addend": addend})
    return {"format": "COFF", "llvm_binary_type": 5, "sections": sections, "symbols": symbols}


def _macho_commands(raw, command_count, limit):
    cursor = 32
    sections = []
    commands = {}
    ranges = [(0, limit, "headers")]
    for _ in range(command_count):
        require(cursor + 8 <= limit, "truncated Mach-O load command")
        kind, size = struct.unpack_from("<II", raw, cursor)
        require(size >= 8 and size % 8 == 0 and size <= limit - cursor, "invalid Mach-O command size")
        require(kind in (0x19, 0x32, 2, 0x0b) and kind not in commands, "unsupported or duplicate Mach-O command")
        if kind == 0x19:
            require(size >= 72, "truncated Mach-O segment")
            _, _, name, address, extent, file_offset, file_size, maximum, initial, count, flags = \
                struct.unpack_from("<II16sQQQQiiII", raw, cursor)
            require(0 < count < 128 and size == 72 + 80 * count, "invalid Mach-O section inventory")
            require(name == b"\0" * 16 and flags == 0 and 0 <= initial <= 7 and 0 <= maximum <= 7
                    and initial & ~maximum == 0, "unsupported Mach-O object segment")
            bounded(raw, file_offset, file_size, "Mach-O segment contents")
            commands[kind] = {"address": address, "size": extent, "file_offset": file_offset,
                              "file_size": file_size, "maximum_protection": maximum, "initial_protection": initial}
            for index in range(count):
                offset = cursor + 72 + 80 * index
                name = fixed_name(raw, offset, 16)
                segment = fixed_name(raw, offset + 16, 16)
                start, length, contents, alignment, relocations, relocation_count, section_flags, r1, r2, r3 = \
                    struct.unpack_from("<QQ8I", raw, offset + 32)
                require((section_flags & 0xff) in (0, 0x0b) and r1 == r2 == r3 == 0,
                        "unsupported Mach-O section storage")
                require(alignment < 32 and start % (1 << alignment) == 0
                        and contents % (1 << alignment) == 0, "invalid Mach-O section alignment")
                require(address <= start <= address + extent and length <= address + extent - start,
                        "Mach-O section exceeds segment address range")
                require(file_offset <= contents <= file_offset + file_size and length <= file_offset + file_size - contents,
                        "Mach-O section exceeds segment contents")
                data = bounded(raw, contents, length, "Mach-O section contents")
                require(relocation_count < 128, "unexpectedly many Mach-O relocations")
                bounded(raw, relocations, 8 * relocation_count, "Mach-O relocations")
                ranges.extend(((contents, length, name), (relocations, 8 * relocation_count, name + " relocations")))
                sections.append({"index": index + 1, "name": name, "segment": segment, "address": start,
                                 "size": length, "flags": section_flags, "alignment": alignment,
                                 "file_offset": contents, "relocation_offset": relocations,
                                 "relocation_count": relocation_count, "contents_hex": data.hex(), "relocations": []})
        elif kind == 2:
            require(size == 24, "invalid Mach-O symbol command")
            commands[kind] = struct.unpack_from("<4I", raw, cursor + 8)
        elif kind == 0x32:
            require(size == 24, "unsupported Mach-O build-version tools")
            platform, minimum, sdk, tools = struct.unpack_from("<4I", raw, cursor + 8)
            require(tools == 0, "unsupported Mach-O build-version tools")
            commands[kind] = {"platform": platform, "minimum_os": minimum, "sdk": sdk}
        else:
            require(size == 80, "invalid Mach-O dynamic symbol command")
            values = struct.unpack_from("<18I", raw, cursor + 8)
            require(not any(values[6:]), "unsupported Mach-O indirect/dynamic symbol tables")
            commands[kind] = values[:6]
        cursor += size
    require(cursor == limit and set(commands) == {0x19, 0x32, 2, 0x0b}, "incomplete Mach-O command inventory")
    disjoint([(section["address"], section["size"], section["name"]) for section in sections], "Mach-O section addresses")
    return sections, commands, ranges


def _macho_symbols(raw, table, sections, dynamic, ranges):
    symbol_offset, count, strings, string_size = table
    require(0 < count < 128 and string_size > 0, "invalid Mach-O symbol/string count")
    bounded(raw, symbol_offset, 16 * count, "Mach-O symbols")
    bounded(raw, strings, string_size, "Mach-O strings")
    ranges.extend(((symbol_offset, 16 * count, "symbols"), (strings, string_size, "strings")))
    symbols = []
    for index in range(count):
        displacement, symbol_type, section_index, descriptor, value = struct.unpack_from("<IBBHQ", raw, symbol_offset + 16 * index)
        require(displacement < string_size, "invalid Mach-O symbol name offset")
        name = string_name(raw, strings + displacement, strings + string_size)
        require(name and symbol_type in (0x01, 0x0e, 0x0f) and descriptor == 0,
                "unsupported Mach-O symbol type or linkage attributes")
        defined = symbol_type & 0x0e == 0x0e
        section = None
        if defined:
            require(1 <= section_index <= len(sections), "invalid Mach-O symbol section")
            section = sections[section_index - 1]
            require(section["address"] <= value < section["address"] + section["size"],
                    "Mach-O symbol outside its section")
        else:
            require(section_index == value == 0, "unsupported Mach-O common or contradictory undefined symbol")
        symbols.append({"index": index, "name": name, "definition": "defined" if defined else "undefined",
                        "section_index": section_index, "section_name": section["name"] if section else None,
                        "value": value, "section_offset": value - section["address"] if section else None,
                        "type": symbol_type, "descriptor": descriptor, "external_linkage": bool(symbol_type & 1)})
    local, local_count, external, external_count, undefined, undefined_count = dynamic
    require(local == 0 and external == local_count and undefined == external + external_count
            and undefined + undefined_count == count, "invalid Mach-O dynamic symbol partitions")
    require(all(not symbol["external_linkage"] and symbol["definition"] == "defined" for symbol in symbols[:external])
            and all(symbol["external_linkage"] and symbol["definition"] == "defined" for symbol in symbols[external:undefined])
            and all(symbol["external_linkage"] and symbol["definition"] == "undefined" for symbol in symbols[undefined:]),
            "Mach-O symbol classifications contradict dynamic partitions")
    return symbols


def _signed(value, bits):
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def _macho_addend(raw, section, position, kind, width):
    data = bounded(raw, section["file_offset"] + position, width, "Mach-O relocation field")
    word = int.from_bytes(data, "little")
    if kind in (0, 1):
        return word, None
    if kind == 2:
        require(word & 0x7c000000 == 0x14000000, "BRANCH26 does not reference a B/BL encoding")
        return _signed(word & 0x03ffffff, 26) * 4, {"operation": "call" if word & 0x80000000 else "branch"}
    if kind == 3:
        require(word & 0x9f000000 == 0x90000000, "PAGE21 does not reference an ADRP encoding")
        immediate = ((word >> 5) & 0x7ffff) << 2 | ((word >> 29) & 3)
        return _signed(immediate, 21) * 4096, {"operation": "page-address", "register": word & 31}
    # Only the fixture's scaled 64-bit unsigned-offset LDR/STR fields are
    # supported. Other PAGEOFF12 encodings require a separate decoder contract.
    opcode = word & 0xffc00000
    require(opcode in (0xf9400000, 0xf9000000), "unsupported PAGEOFF12 instruction encoding")
    return ((word >> 10) & 0xfff) * 8, {"operation": "load64" if opcode == 0xf9400000 else "store64",
                                      "base_register": (word >> 5) & 31, "register": word & 31}


def _macho_relocations(raw, section, sections, symbols):
    records = []
    for index in range(section["relocation_count"]):
        position, info = struct.unpack_from("<II", raw, section["relocation_offset"] + 8 * index)
        require(not position & 0x80000000, "unsupported scattered Mach-O relocation")
        kind = info >> 28
        width = 1 << ((info >> 25) & 3)
        external = bool((info >> 27) & 1)
        pc_relative = bool((info >> 24) & 1)
        target_index = info & 0x00ffffff
        require(kind in MACHO_RELOCATIONS, "unsupported ARM64 Mach-O relocation type")
        require(width == (8 if kind in (0, 1) else 4) and pc_relative == (kind in (2, 3)),
                "unsupported Mach-O relocation width or PC-relative behavior")
        require(position <= section["size"] and width <= section["size"] - position,
                "Mach-O relocation field exceeds section")
        if external:
            require(target_index < len(symbols), "invalid Mach-O relocation symbol")
            target = symbols[target_index]
            target_section = target["section_index"]
            target_name, target_value = target["name"], target["value"]
        else:
            require(kind == 0 and 1 <= target_index <= len(sections), "unsupported or invalid Mach-O local relocation")
            target = sections[target_index - 1]
            target_section = target_index
            target_name, target_value = target["name"], target["address"]
        addend, instruction = _macho_addend(raw, section, position, kind, width)
        record = {"index": index, "section_index": section["index"], "section_name": section["name"],
                  "offset": position, "type": kind, "type_name": MACHO_RELOCATIONS[kind],
                  "width": width, "pc_relative": pc_relative, "external": external,
                  "reference_kind": "symbol-table" if external else "section-ordinal",
                  "target_index": target_index, "target_name": target_name,
                  "target_section_index": target_section,
                  "target_section_name": sections[target_section - 1]["name"] if target_section else None,
                  "target_definition": target["definition"] if external else "section",
                  "target_value": target_value, "addend": addend}
        if instruction is not None:
            record["instruction_field"] = instruction
        records.append(record)

    for index, record in enumerate(records):
        if record["type"] != 1:
            continue
        require(index + 1 < len(records), "missing Mach-O SUBTRACTOR/UNSIGNED pair")
        following = records[index + 1]
        require(following["type"] == 0 and following["offset"] == record["offset"]
                and following["width"] == record["width"] and following["external"] and record["external"]
                and not following["pc_relative"] and not record["pc_relative"],
                "invalid Mach-O SUBTRACTOR/UNSIGNED pair")
        addend = _signed(record["addend"], record["width"] * 8)
        record.update(addend=addend, pair_index=index + 1, pair_role="subtrahend")
        following.update(addend=addend, pair_index=index, pair_role="minuend")
    section["relocations"] = records


def decode_macho(raw):
    bounded(raw, 0, 32, "Mach-O header")
    magic, cpu, subtype, kind, count, size, flags, reserved = struct.unpack_from("<8I", raw)
    require(magic == 0xfeedfacf and cpu == 0x0100000c and subtype == 0 and kind == 1 and reserved == 0,
            "not a supported ARM64 Mach-O relocatable object")
    require(0 < count < 128, "invalid Mach-O load-command count")
    bounded(raw, 32, size, "Mach-O load commands")
    sections, commands, ranges = _macho_commands(raw, count, 32 + size)
    symbols = _macho_symbols(raw, commands[2], sections, commands[0x0b], ranges)
    disjoint(ranges, "Mach-O storage")
    for section in sections:
        _macho_relocations(raw, section, sections, symbols)
    return {"format": "Mach-O", "llvm_binary_type": 12, "flags": flags, "sections": sections,
            "symbols": symbols, "segment": commands[0x19], "build_version": commands[0x32]}


def decode_object(raw, target):
    if target["format"] == "COFF":
        return decode_coff(raw)
    require(target["format"] == "Mach-O", "unsupported native object format")
    return decode_macho(raw)


def legacy_observation(decoded):
    """Original captured fields only; new reconstruction never rewrites a receipt."""
    return {"llvm_binary_type": decoded["llvm_binary_type"],
            "sections": [{"name": section["name"], "size": section["size"],
                          "relocations": [{"offset": record["offset"], "type": record["type"]}
                                          for record in section["relocations"]]}
                         for section in decoded["sections"]],
            "symbols": [{"name": symbol["name"]} for symbol in decoded["symbols"]]}


def _coff_fixture(decoded):
    sections = decoded["sections"]
    expected_sections = [(".text", 55, 0x60500020), (".data", 16, 0xc0400040),
                         (".bss", 0, 0xc0300080), (".xdata", 8, 0x40300040), (".pdata", 12, 0x40300040)]
    require([(s["name"], s["size"], s["flags"]) for s in sections] == expected_sections,
            "COFF historical fixture section relationships differ")
    expected_symbols = [(0, ".text", 1, 0, 0, 3, 1), (2, ".data", 2, 0, 0, 3, 1),
                        (4, ".bss", 3, 0, 0, 3, 1), (6, ".xdata", 4, 0, 0, 3, 1),
                        (8, ".pdata", 5, 0, 0, 3, 1), (10, "@feat.00", -1, 0, 0, 3, 0),
                        (11, "host0_sum6", 1, 0, 0x20, 2, 0), (12, "host0_state", 2, 0, 0, 2, 0),
                        (13, "host0_external", 0, 0, 0, 2, 0), (14, "host0_slot", 2, 8, 0, 2, 0),
                        (15, ".file", -2, 0, 0, 103, 1)]
    fields = ("index", "name", "section_index", "value", "type", "storage_class", "auxiliary_count")
    require([tuple(symbol[field] for field in fields) for symbol in decoded["symbols"]] == expected_symbols,
            "COFF historical fixture symbol definitions differ")
    require(decoded["symbols"][-1]["source_file"] == "host0-shared.ll", "COFF fixture source-file identity differs")
    expected_relocations = [
        (".text", 30, 4, 12, "host0_state", 0), (".text", 35, 4, 13, "host0_external", 0),
        (".text", 45, 4, 12, "host0_state", 0), (".data", 8, 1, 12, "host0_state", 0),
        (".pdata", 0, 3, 0, ".text", 0), (".pdata", 4, 3, 0, ".text", 55),
        (".pdata", 8, 3, 6, ".xdata", 0)]
    fields = ("section_name", "offset", "type", "target_index", "target_name", "addend")
    require([tuple(record[field] for field in fields) for section in sections for record in section["relocations"]]
            == expected_relocations, "COFF historical fixture relocation relationships differ")
    require(struct.unpack("<QQ", bytes.fromhex(sections[1]["contents_hex"])) == (7, 0),
            "COFF global initializer or relocation addend differs")
    # The existing bounded specimen has UNWIND_INFO v1, a five-byte prologue,
    # UWOP_ALLOC_SMALL(32) at offset 5 and UWOP_PUSH_NONVOL(RSI) at offset 1.
    require(bytes.fromhex(sections[3]["contents_hex"]) == bytes((1, 5, 2, 0, 5, 0x32, 1, 0x60)),
            "COFF fixture native unwind record differs")
    return {"function_range": {"section": ".text", "begin": 0, "end": 55},
            "unwind": {"section": ".xdata", "prologue_bytes": 5, "stack_allocation": 32,
                       "saved_register": "RSI", "reference_section": ".pdata"}}


def _macho_fixture(decoded):
    sections = decoded["sections"]
    expected_sections = [("__text", "__TEXT", 0, 60, 0x80000400, 2), ("__data", "__DATA", 64, 16, 0, 3),
                         ("__compact_unwind", "__LD", 80, 32, 0x02000000, 3),
                         ("__eh_frame", "__TEXT", 112, 64, 0x6800000b, 3)]
    require([(s["name"], s["segment"], s["address"], s["size"], s["flags"], s["alignment"])
             for s in sections] == expected_sections,
            "Mach-O historical fixture section relationships differ")
    require(decoded["flags"] == 0x2000 and decoded["segment"]["initial_protection"] == 7
            and decoded["segment"]["maximum_protection"] == 7
            and decoded["build_version"] == {"platform": 1, "minimum_os": 0x000f0000, "sdk": 0},
            "Mach-O historical fixture platform or section protections differ")
    expected_symbols = [(0, "ltmp0", 1, 0, 0x0e), (1, "ltmp1", 2, 64, 0x0e),
                        (2, "ltmp2", 3, 80, 0x0e), (3, "ltmp3", 4, 112, 0x0e),
                        (4, "_host0_slot", 2, 72, 0x0f), (5, "_host0_state", 2, 64, 0x0f),
                        (6, "_host0_sum6", 1, 0, 0x0f), (7, "_host0_external", 0, 0, 0x01)]
    fields = ("index", "name", "section_index", "value", "type")
    require([tuple(symbol[field] for field in fields) for symbol in decoded["symbols"]] == expected_symbols,
            "Mach-O historical fixture symbol definitions differ")
    expected_relocations = [
        ("__text", 48, 4, True, 5, "_host0_state", 0), ("__text", 36, 2, True, 7, "_host0_external", 0),
        ("__text", 28, 4, True, 5, "_host0_state", 0), ("__text", 16, 3, True, 5, "_host0_state", 0),
        ("__data", 8, 0, True, 5, "_host0_state", 0), ("__compact_unwind", 0, 0, False, 1, "__text", 0),
        ("__eh_frame", 28, 1, True, 3, "ltmp3", -28), ("__eh_frame", 28, 0, True, 6, "_host0_sum6", -28)]
    fields = ("section_name", "offset", "type", "external", "target_index", "target_name", "addend")
    require([tuple(record[field] for field in fields) for section in sections for record in section["relocations"]]
            == expected_relocations, "Mach-O historical fixture relocation relationships differ")
    text = {record["offset"]: record for record in sections[0]["relocations"]}
    require(text[16]["instruction_field"] == {"operation": "page-address", "register": 19}
            and text[28]["instruction_field"] == {"operation": "load64", "base_register": 19, "register": 20}
            and text[48]["instruction_field"] == {"operation": "store64", "base_register": 19, "register": 0}
            and text[36]["instruction_field"] == {"operation": "call"},
            "Mach-O fixture relocated instruction fields disagree")
    require(struct.unpack("<QQ", bytes.fromhex(sections[1]["contents_hex"])) == (7, 0),
            "Mach-O global initializer or relocation addend differs")
    compact = struct.unpack("<QIIQQ", bytes.fromhex(sections[2]["contents_hex"]))
    require(compact == (0, 60, 0x03000000, 0, 0), "Mach-O compact-unwind function range differs")
    frame = bytes.fromhex(sections[3]["contents_hex"])
    # Bind the exact historical CIE interpretation: version 1, zR augmentation,
    # code/data alignment 1/-8, return register 30, PC-relative native-width FDE
    # pointer (0x10), and initial CFA sp+0. Changing R to absolute would change
    # the meaning of the otherwise unchanged subtraction-pair field below.
    require(frame[:20] == struct.pack("<II", 16, 0) + b"\x01zR\x00\x01\x78\x1e\x01\x10\x0c\x1f\x00"
            and struct.unpack_from("<IIqQ", frame, 20) == (40, 24, -28, 60),
            "Mach-O fixture CIE/FDE range or relative reference differs")
    pair = sections[3]["relocations"]
    require(pair[0].get("pair_index") == 1 and pair[1].get("pair_index") == 0,
            "Mach-O fixture unwind subtraction pair absent")
    return {"function_range": {"section": "__text", "begin": 0, "end": 60},
            "page_address_group": {"section": "__text", "page_offset": 16, "access_offsets": [28, 48],
                                   "target": "_host0_state", "base_register": "x19",
                                   "kind": "address-materialization relationship, not a paired relocation record"},
            "unwind": {"compact_range": 60, "fde_range": 60,
                       "fde_pointer_encoding": "DW_EH_PE_pcrel | DW_EH_PE_absptr",
                       "pair": {"section": "__eh_frame", "offset": 28, "subtrahend": "ltmp3",
                                "minuend": "_host0_sum6", "addend": -28,
                                "expression": "_host0_sum6 - ltmp3 - 28"}}}


def validate_fixture_object(decoded, target):
    """Validate the reviewed historical specimen contract, without trusting its digest."""
    require(decoded["format"] == target["format"], "object fixture format differs")
    facts = _coff_fixture(decoded) if decoded["format"] == "COFF" else _macho_fixture(decoded)
    return {"contract": "HOST0-LLVM19-CAPI-1-object-relationships", "format": decoded["format"],
            "symbols": decoded["symbols"],
            "sections": [{key: section[key] for key in ("index", "name", "size", "flags", "alignment", "segment", "address")
                          if key in section}
                         for section in decoded["sections"]],
            "relocations": [record for section in decoded["sections"] for record in section["relocations"]],
            "global_initializers": {"host0_state": 7, "host0_slot": "host0_state", "pointer_addend": 0},
            **facts,
            "limitations": ["Historical object structure and selected relocation fields only; no complete instruction decoding",
                            "Mach-O function role follows the fixture and executable section; nlist has no function-type field",
                            "No assembly/object machine-code equivalence, native linking, execution or ABI qualification"]}
