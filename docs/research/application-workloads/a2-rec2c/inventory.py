"""Emit ordered PE evidence from the private inputs. Never run a guest or Forge."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
F1 = HERE.parent / "a2-rec2b1"
sys.path.insert(0, str(F1))
import probe

require = probe.require
prior = probe.prior


def read_tables(private, name):
    tree = private / (name + "-1")
    base, header, end, options = prior["prior"]["independent"](tree, name)
    data = (tree / "bin/qrencode.exe").read_bytes()
    layout = prior["prior"]["Layout"](data)
    require(base == 0x140000000, "preferred base")
    listing = (tree / "gnu-asm.txt").read_text()
    starts = {int(pc, 16) - base for pc in re.findall(r"^\s*([0-9a-f]+):\t", listing, re.M)}
    tables = {header[1]: (header[5], options)}
    if name == "Debug":
        extra, _, _, _ = prior["previous"]["inspect_debug"](tree, base)
        for _, jump, _, _, _, table, *targets in extra:
            tables[jump] = table, targets
    else:
        # Cross-check all three JMPs, the full GNU listing, unwind record and imports.
        inventory = prior["release"](tree, base, header, end, options)
        require((header[0], end) == (0x17400, 0x17f5a), "Release function")
        for row, expected in zip(inventory["tables"], [(119, 20), (42, 5), (14, 12)], strict=True):
            require((row["count"], row["distinct"]) == expected, row)
            table, jump = int(row["table"], 16), int(row["jump"], 16)
            targets = [table + struct.unpack_from("<i", data, layout.file_offset(table+4*i))[0]
                       for i in range(row["count"])]
            tables[jump] = table, targets
        for start, encoded in [
                (0x175b9, "3c29 0f87d9030000 488d15943a0000 0fb6c0 48630482 4801d0 ffe0"),
                (0x178c8, "833dd5be00000d 0f8734040000 8b05c9be0000 488d1522380000 48630482 4801d0 ffe0")]:
            require(data.startswith(bytes.fromhex(encoded), layout.file_offset(start)), hex(start))

    require(layout.directory(10) == layout.directory(13) == (0, 0), "load config or delay imports")
    tls, _ = layout.directory(9)
    index = struct.unpack_from("<Q", data, layout.file_offset(tls) + 16)[0] - base
    iat, size = layout.directory(12)
    require(all(iat <= slot <= iat + size - 8 for slot in layout.imported_slots().values()), "IAT")
    excluded = [(iat, size), (index, 4)] + [(site, 8) for site in layout.dir64_fields()]
    for table, targets in tables.values():
        stop = table + len(targets)*4
        section = layout.section_header(table)
        require(layout.section_header(stop-1) == section and
                layout.file_offset(stop-1) - layout.file_offset(table) == stop-table-1 and
                layout.u32(section+36) & 0xf0000000 == 0x40000000, "unstable storage")
        require(not any(site < stop and table < site+length for site, length in excluded), "write")
        require(set(targets) <= starts and all(layout.u32(layout.section_header(t)+36) & 0x20000000
                                             for t in targets), "target")
    return sha256(data).hexdigest(), tables


def historical(name, record, tables):
    events = record["events"]
    decoded, _, _, _ = probe.decode(events)
    require(all(record["proof"][k] == v for k, v in decoded.items()), "F1 event drift")
    expected = tables if name == "Debug" else {0x17478: tables[0x17478]}
    require([int(row["jump"], 16) for row in decoded["tables"]] == list(expected), "read order")
    for jump, (table, targets) in expected.items():
        observed = [int(s.split()[2]) for s in events.splitlines() if s.startswith(f"dest {jump} ")]
        require(observed == targets and f"table {jump} {table} {len(targets)}\n" in events, hex(jump))
    if name == "Debug":
        require(len(decoded["validated_guards"]) == 5 and not decoded["saved"], name)
        return
    rows = decoded["saved"]
    require(len({row["site"] for row in rows}) == len(rows) == 13 and
            "0x17400" not in decoded["validated_guards"], name)
    for i, row in enumerate(rows):
        site = record["proof"]["sites"][row["site"]]
        require(row["states"] == row["edges"] == 9+7*i and not row["recheck"] and
                row["slot"] == "0x253b0" and row["verdict"] == "ok" and
                site["binding"] == ["0x253b0", "msvcrt.dll", "_stricmp", 2] and
                not site["published_slot"] and not site["function_validated"], row)


def main(private):
    evidence = json.loads((F1 / "follow-up/trace.json").read_text())
    require(evidence["tools"]["corrected"]["revision"] == "fd30bef63792dcf47bac99bc71c45b9edc634d2d",
            "wrong F1 producer")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["image", "jump_rva", "table_rva", "index", "signed_rel32", "target_rva"])
    for name in ("Debug", "Release"):
        digest, tables = read_tables(private, name)
        source = evidence["inputs"][name]
        require(source["sha256"] == digest, name)
        historical(name, source["corrected"], tables)
        for jump, (table, targets) in tables.items():
            for i, target in enumerate(targets):
                writer.writerow([name, hex(jump), hex(table), i, target-table, hex(target)])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
