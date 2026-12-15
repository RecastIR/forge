"""Controlled non-executable views for the CPU.3e Python comparison functions."""
import struct

import matrix
from origins import check, sha


def layout(name, entries):
    """Only the field windows read by the pinned owners. Neither DOS nor PE signature."""
    import memory_event_reference as reference
    exports = {entry: 0x1000+64*i for i, entry in enumerate(sorted(entries), 1)}
    text = bytearray(64*(len(exports)+1))
    for entry, rva in exports.items():
        window = bytes.fromhex(reference.BODY_HEX.get(entry, ""))
        check(len(window) < 64 and (window or entry.startswith("repeat_")), entry)
        pos = rva-0x1000
        text[pos:pos+len(window)] = window
    check(len(text) <= 4096, "controlled code extent")
    sections = [(".text", 0x1000, text, "r-x")]
    for label, rva, size in matrix.SECTIONS[name]:
        data = bytes(size)
        if label == ".literal":
            data = bytes.fromhex("123456789abcdef0")+struct.pack("<Q", matrix.BASE+rva)
        elif label == ".mutable":
            data = struct.pack("<QQ", 0x1234, matrix.BASE+rva)
        check(size == len(data), label)
        sections.append((label, rva, data, "rw-" if label == ".mutable" else "r--"))

    raw = bytearray(200+40*len(sections))
    raw[:4] = b"Q5a!"
    struct.pack_into("<I", raw, 60, 64)
    struct.pack_into("<HH", raw, 68, 0x8664, len(sections))
    struct.pack_into("<H", raw, 84, 112)
    struct.pack_into("<I", raw, 104, 4096)
    struct.pack_into("<Q", raw, 112, matrix.BASE)
    info = []
    for i, (label, rva, data, permissions) in enumerate(sections):
        size, offset = len(data), len(raw)
        flags = {"r-x": 0x60000000, "r--": 0x40000000, "rw-": 0xc0000000}[permissions]
        struct.pack_into("<8sIIII12xI", raw, 200+40*i, label.encode(), size, rva, size, offset, flags)
        raw.extend(data)
        info.append(dict(name=label, rva=hex(rva), virtual_size=size, raw_size=size,
                         file_offset=offset, permissions=permissions))

    module = dict(image_base_va=hex(matrix.BASE), entry_point_rva="0x1000", sections=info,
                  exports=[dict(names=[k], rva=hex(v)) for k, v in exports.items()])
    output = "Format: COFF-x86-64\nAddressSize: 64bit\n"
    for key, rva in exports.items():
        output += f"Export {{\n  Name: {key}\n  RVA: {hex(rva)}\n}}\n"
    facts = dict(size=len(raw), sha256=sha(raw), exports=exports, pe_hex=raw.hex(), readobj_stdout=output)
    return module, facts


def adjacent(original, module):
    from copy import deepcopy
    from pe_layout import Layout
    data, updated = bytearray(original), deepcopy(module)
    sections = {s["name"]: s for s in updated["sections"]}
    left, right = sections[".literal"], sections[".mutable"]
    start, end = int(left["rva"], 16), int(right["rva"], 16)
    Layout(data).abut_writable_sections(start, end)
    left.update(virtual_size=end-start, permissions=right["permissions"])
    return bytes(data), updated


def reference_envelope(folder, facts, readobj):
    """Serialize independent formulas. Never initialize or run the reference engine."""
    import memory_event_reference as owner
    sources = {path: owner.identity(folder/path) for path in owner.SOURCE_PATHS}
    cases, mutations = owner._prepared_rows(facts, None)

    def observations(items):
        return [dict(id=key, definition=definition, observation=expected, status="completed",
                     stage="comparison", reason="Q5a simulated formula only", failure=None)
                for key, definition, _, _, expected in items]

    # Fields identifying a native environment are required by this schema.
    # The enclosing role and this label always identify these data as simulated.
    return dict(schema=owner.SCHEMA, reference="fresh-unicorn-2.1.4", profile=owner.PROFILE,
                host="simulation only", python="3.12.16", unicorn_version="2.1.4", unicorn_core_version=[2, 1, 4],
                readobj=readobj, sources=sources, sources_after=sources, fixtures=facts,
                cases=observations(cases), mutations=observations(mutations),
                managed_contract_formulas=owner.managed_formulas(facts),
                costs=dict(reference_execution_seconds=0, total_seconds=0), limitations=owner.LIMITATIONS,
                preparation=dict(status="completed", stage="preparation", failure=None),
                collection_complete=True, status="passed", testing_control=None, interruption=None)


def ir_views(key, observe):
    import memory_events as owner
    raw = ('target triple = "arm64-apple-macosx11.0.0"\n'
           f'; Q5a controlled text for {key}\n'
           'declare ptr @forge_lifted_artifact()\n'
           'declare void @forge_rt_report_scalar_boundary()\n'
           'declare ptr @forge_rt_resolve_process_scalar()\n'
           + owner.ENTRY + '  call void @forge_rt_report_scalar_boundary()\n'
           '  %address = call ptr @forge_rt_resolve_process_scalar()\n  ret void\n}\n')
    baseline = owner.observe_ir(raw) if observe else raw
    return raw.encode(), baseline.encode(), (baseline+"; simulated O2\n").encode()


def product(kind, previous):
    # The pinned structural tests check four integer fields. No load commands or code.
    return struct.pack("<IIII", 0xfeedfacf, 0x100000c, 0, kind)+bytes(16)+previous
