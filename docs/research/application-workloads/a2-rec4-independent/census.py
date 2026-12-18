"""Classify every register and memory CALL in both pinned ledgers by how its target arrives."""

import sys
from collections import defaultdict

import ledger
from ledger import require

EXPECTED = {"Debug": 134, "Release": 126}


def storage(image, slot):
    """Where a RIP-relative pointer field lives, in the terms the recovery rules use."""
    if slot in image.imports:
        return "iat"
    _, permissions = image.section(slot)
    return "cell" if "w" in permissions else "rodata"


def source(image, pc, register):
    """What one defining instruction puts in the register: a class and the field it reads."""
    text = image.rows[pc]["assembly"].split(" #")[0]
    if image.rows[pc]["opcode"].startswith("CALL"):
        return "result", ""
    if not text.startswith(f"mov {register}, qword ptr ["):
        return "computed", ""

    slot = image.rip(pc)
    if slot is not None:
        return storage(image, slot), f"{slot:#x}"

    plain = ledger.operand(text)
    if plain and plain[1] in ("rsp", "rbp"):
        return "frame", f"{plain[1]}{plain[2]:+#x}"
    return "pointer", ""


def frame_values(image, load):
    """Classes of every store that reaches a frame load, the calls crossed and an open entry."""
    _, base, delta = ledger.operand(image.rows[load]["assembly"])

    def overlaps(pc):
        text = image.rows[pc]["assembly"].split(" #")[0]
        store = ledger.operand(text) if image.store(pc) else None
        return (bool(store) and store[1] == base and store[2] < delta + 8 and
                delta < store[2] + store[0])

    stores, crossed, opened = ledger.reaching(image, load, overlaps)
    values = set()
    for pc in stores:
        text = image.rows[pc]["assembly"].split(" #")[0]
        width, _, at = ledger.operand(text)
        register = ledger.canonical(text.split(", ")[-1])
        if (width, at) != (8, delta) or register is None:
            values.add(("partial", f"{pc:#x}"))
            continue

        definitions, _, entered = ledger.reaching(
            image, pc, lambda at: ledger.writes_register(image, at, register))
        values.update(source(image, definition, register) for definition in definitions)
        if entered:
            values.add(("parameter", ""))

    calls = sorted(pc for pc in crossed if image.rows[pc]["opcode"].startswith("CALL"))
    return values, stores, calls, crossed, opened


def classify(image, pc):
    """Shape, storage field, structural target and producers of one indirect CALL."""
    row = image.rows[pc]
    text = row["assembly"].split(" #")[0]
    if row["opcode"] == "CALL64m":
        slot = image.rip(pc)
        if slot is None:
            return "table-memory", row["edge"].partition("@")[2], row["ordered_targets"], [pc]
        kind = storage(image, slot)
        target = image.imports[slot][1] if kind == "iat" else row["ordered_targets"]
        return f"{kind}-memory", f"{slot:#x}", target, [pc]

    register = text.split()[1]
    producers, _, opened = ledger.reaching(
        image, pc, lambda at: ledger.writes_register(image, at, register))
    ordered = sorted(producers)
    if row["edge"].startswith("initial-va64"):
        return "table-register", row["edge"].partition("@")[2], row["ordered_targets"], ordered

    sources = {source(image, producer, register) for producer in producers}
    if opened:
        sources.add(("parameter", ""))
    if len(sources) != 1:
        return "mixed-register", "", "", ordered

    (kind, field), = sources
    if kind in ("iat", "cell", "rodata"):
        slot = int(field, 16)
        target = image.imports[slot][1] if kind == "iat" else row["ordered_targets"]
        adjacent = (image.preds[pc] == ordered and
                    ordered[0] + int(image.rows[ordered[0]]["size"]) == pc)
        return f"{kind}-{'adjacent' if adjacent else 'held'}", field, target, ordered

    if kind == "frame":
        values = set().union(*(frame_values(image, producer)[0] for producer in producers))
        imports = [image.imports[int(slot, 16)][1] for origin, slot in values if origin == "iat"]
        target = imports[0] if len(values) == len(imports) == 1 else ""
        return "frame-reload", field, target, ordered
    return f"{kind}-register", "", "", ordered


def census(image):
    sites = []
    for pc in image.order:
        row = image.rows[pc]
        if row["opcode"] not in ("CALL64r", "CALL64m"):
            continue

        shape, field, target, producers = classify(image, pc)
        edge = row["edge"].partition("@")[0]
        # The reviewed A2.1 edge labels are an independent classification of the same rows.
        agrees = {"IAT": shape == "iat-memory", "IAT-load": shape == "iat-adjacent",
                  "initial-iob": shape in ("cell-adjacent", "cell-memory"),
                  "initial-va64": shape.startswith("table-"),
                  "unknown": shape.endswith(("-held", "-reload", "-register"))}[edge]
        require(agrees, f"{image.name} {pc:#x}: {shape} against ledger edge {edge}")
        sites.append({"image": image.name, "rva": pc, "function": image.label(image.owner[pc]),
                      "opcode": row["opcode"], "shape": shape, "field": field,
                      "target": target, "producers": producers, "edge": edge,
                      "reachable": row["static_candidate"] == "true"})

    require(len(sites) == EXPECTED[image.name], f"{image.name} census size")

    # A held copy of a cell has the initializer that the direct sites of the same cell record.
    initial = {site["field"]: site["target"] for site in sites if site["edge"] == "initial-iob"}
    for site in sites:
        if site["shape"] == "cell-held":
            site["target"] = initial.get(site["field"], "")
    return sites


def field_name(image, field):
    if not field.startswith("0x") or int(field, 16) in image.imports:
        return ""
    names = [name for name in image.symbols.get(int(field, 16), ()) if not name.startswith(".")]
    return f"{field} {names[0]}" if names else ""


def main():
    images = ledger.load()
    everything = {name: census(image) for name, image in images.items()}
    if sys.argv[1:] == ["--sites"]:
        print("image\trva\tfunction\topcode\tshape\tfield\ttarget\tproducers\tledger_edge\treachable")
        for name, sites in everything.items():
            for site in sites:
                print(name, f"{site['rva']:#x}", site["function"], site["opcode"], site["shape"],
                      site["field"] or "-", site["target"] or "-",
                      ",".join(f"{producer:#x}" for producer in site["producers"]) or "-",
                      site["edge"], str(site["reachable"]).lower(), sep="\t")
        return

    require(not sys.argv[1:], "usage: census.py [--sites]")
    print("image\tshape\tsites\treachable\ttarget_known\tfields\tfirst\tfield_names")
    for name, sites in everything.items():
        groups = defaultdict(list)
        for site in sites:
            groups[site["shape"]].append(site)
        for shape in sorted(groups):
            members = groups[shape]
            fields = sorted({site["field"] for site in members if site["field"]})
            named = sorted(filter(None, (field_name(images[name], field) for field in fields)))
            print(name, shape, len(members), sum(site["reachable"] for site in members),
                  sum(bool(site["target"]) for site in members), len(fields),
                  f"{members[0]['rva']:#x}", "; ".join(named) or "-", sep="\t")


if __name__ == "__main__":
    main()
