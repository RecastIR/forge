"""Compare a site-closed and an image-closed target set on the committed PE metadata.

The archive holds no data bytes. A relocated cell's value is known only where a linker symbol
pair or a reviewed A2.1 table edge names it. Every other cell stays in the unknown column.
"""

import re
import sys
from collections import Counter, defaultdict

import census
import ledger
from ledger import require


def executable(image, rva):
    return "x" in image.section(rva)[1]


def pointees(image):
    """Relocated cells whose initial value the committed evidence names, and where it points."""
    unique = defaultdict(list)
    for rva, names in image.symbols.items():
        for name in names:
            unique[name].append(rva)

    known = {}
    for cell in image.relocations:
        for name in image.symbols.get(cell, ()):
            indirect = re.fullmatch(r"(?:\.refptr\.|__imp_)(.+)", name)
            if indirect and len(unique.get(indirect[1], ())) == 1:
                known[cell] = unique[indirect[1]][0]

    for pc in image.order:
        row = image.rows[pc]
        kind, _, base = row["edge"].partition("@")
        if kind == "initial-va64":
            for index, target in enumerate(row["ordered_targets"].split(",")):
                slot = int(base, 16) + 8 * index
                require(slot in image.relocations, f"table slot {slot:#x} without a relocation")
                require(known.setdefault(slot, int(target, 16)) == int(target, 16),
                        f"conflicting evidence for slot {slot:#x}")
        elif kind == "initial-iob" and image.rip(pc) is not None:
            # A register call names its cell in the preceding load. membership() checks those.
            cell = image.rip(pc)
            target = int(row["ordered_targets"], 16)
            require(known.get(cell) == target, f"cell {cell:#x} disagrees with its symbol")
    return known


def formed(image):
    """Code addresses that decoded instructions form with a RIP-relative LEA."""
    found = Counter()
    for pc in image.order:
        text = image.rows[pc]["assembly"]
        if text.startswith("lea ") and "[rip" in text and executable(image, image.rip(pc)):
            found[image.rip(pc)] += 1
    return found


def closed(image):
    """The image-closed set this evidence can name, and the cells it cannot resolve."""
    known = pointees(image)
    relocated = {target for target in known.values() if executable(image, target)}
    unknown = [cell for cell in image.relocations if cell not in known]
    members = relocated | set(formed(image)) | {image.entry} | set(image.tls)
    return members, known, relocated, unknown


def membership(image, sites):
    """For every census site: where its candidate comes from and which sets contain it."""
    members, known, _, _ = closed(image)
    entries = set(image.starts)
    for site in sites:
        shape, target = site["shape"], site["target"]
        row = {"shape": shape, "known": bool(target), "import": False, "image": False,
               "outside": False, "entry": False, "relocated": False}
        if shape.startswith("iat-") or shape == "frame-reload":
            # The loader publishes one address per slot. It needs no guest body.
            row["import"] = bool(target)
        elif target:
            targets = [int(entry, 16) for entry in target.split(",")]
            row["image"] = all(entry in members for entry in targets)
            row["outside"] = not row["image"]
            row["entry"] = all(entry in entries for entry in targets)
            field = int(site["field"], 16)
            slots = [field + 8 * index for index in range(len(targets))]
            row["relocated"] = all(slot in image.relocations for slot in slots)
            require(all(known.get(slot) == entry for slot, entry in zip(slots, targets)),
                    f"site {site['rva']:#x} reads a slot with another known value")
        yield row


def main():
    images = ledger.load()
    mode = sys.argv[1:] or ["--shapes"]
    require(mode in (["--shapes"], ["--sets"], ["--cells"]),
            "usage: targets.py [--shapes | --sets | --cells]")
    if mode == ["--cells"]:
        print("image\tcell\tsection\trelocated\tinitial_target\tcall_sites\tloads\t"
              "stores_with_known_destination\taddress_formed_by_lea\t"
              "known_cells_pointing_at_it\tcells_with_unrecorded_value\t"
              "operands_starting_up_to_63_bytes_below\tliteral_rva_or_va_in_code\t"
              "code_section_bytes_not_decoded")
        for name, image in images.items():
            _, known, _, unknown = closed(image)
            sites = [site for site in census.census(image) if site["shape"].startswith("cell-")]
            for cell in sorted({int(site["field"], 16) for site in sites}):
                inside = range(cell, cell + 8)
                loads = stores = leas = below = literal = 0
                for pc in image.order:
                    at = image.rip(pc)
                    store = image.store(pc)
                    # A wide access that starts below the cell can still cover it. So can an
                    # operand that names the cell as a displacement from the image base.
                    below += at is not None and cell - 63 <= at < cell
                    text = image.rows[pc]["assembly"].split(" #")[0]
                    numbers = {int(n, 0)
                               for n in re.findall(r"(?<![\w.])(?:0x[0-9a-f]+|\d+)\b", text)}
                    literal += at is None and any(n in inside or n - ledger.BASE in inside
                                                  for n in numbers)
                    if store and store[0] == "image":
                        stores += store[1] < cell + 8 and cell < store[1] + store[2]
                    elif at in inside:
                        formed_here = image.rows[pc]["assembly"].startswith("lea ")
                        leas += formed_here
                        loads += not formed_here
                print(name, f"{cell:#x}", image.section(cell)[0],
                      str(cell in image.relocations).lower(),
                      f"{known[cell]:#x}" if cell in known else "-",
                      sum(int(site["field"], 16) == cell for site in sites), loads, stores, leas,
                      sum(value in inside for value in known.values()), len(unknown), below,
                      literal, len(image.undecoded), sep="\t")
        return

    if mode == ["--sets"]:
        print("image\tmeasure\tvalue")
        for name, image in images.items():
            members, known, relocated, unknown = closed(image)
            leas = formed(image)
            sections = Counter(image.section(cell)[0] for cell in image.relocations)
            lines = [
                ("recorded function entries", len(image.starts)),
                ("function imports with a loader-published address",
                 sum(identity[1] not in ledger.DATA_IMPORTS for identity in image.imports.values())),
                ("DIR64 relocated cells", len(image.relocations)),
                *((f"DIR64 cells in {section}", count) for section, count in sorted(sections.items())),
                ("cells with a known code value", sum(executable(image, v) for v in known.values())),
                ("cells with a known data value",
                 sum(not executable(image, v) for v in known.values())),
                ("cells whose value the archive does not record", len(unknown)),
                ("distinct code addresses in relocated cells", len(relocated)),
                ("distinct code addresses formed by RIP-relative LEA", len(leas)),
                ("LEA-formed addresses that are recorded entries",
                 sum(target in image.starts for target in leas)),
                ("PE entry and TLS callbacks", 1 + len(image.tls)),
                ("image-closed set named by this evidence", len(members)),
                ("members that are recorded entries", sum(m in image.starts for m in members)),
                ("upper bound with every unknown cell a new code address",
                 len(members) + len(unknown)),
            ]
            for measure, value in lines:
                print(name, measure, value, sep="\t")
        return

    print("image\tshape\tsites\tcandidate_known\timport_address\tin_image_set\toutside_image_set\t"
          "no_candidate\tfield_relocated\ttarget_is_recorded_entry")
    for name, image in images.items():
        groups = defaultdict(list)
        for site, row in zip(sites := census.census(image), membership(image, sites)):
            groups[site["shape"]].append(row)
        for shape in sorted(groups):
            rows = groups[shape]

            def count(key):
                return sum(row[key] for row in rows)

            require(not count("outside"), f"{name} {shape}: a known candidate is outside the set")
            print(name, shape, len(rows), count("known"), count("import"), count("image"),
                  count("outside"), len(rows) - count("known"), count("relocated"),
                  count("entry"), sep="\t")


if __name__ == "__main__":
    main()
