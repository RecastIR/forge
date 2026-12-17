"""Reproduce the bounded Debug getopt_long site ledger from A2.1, without a PE."""

import csv
import hashlib
import io
import json
import re
import sys
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

ARCHIVE = Path(__file__).resolve().parents[1] / "a2-1/evidence/receipts.tar.xz"
DIGEST = "24a433e35ccfd1cd05ab8beb6e6c666521bade90c1d1bc30090e6eec3d62b934"
ROOT = 0xe030
CELL = (0x1c1e0, 0x1c1e8)

# Leaf first. Check the scope and counts against the recorded staged bodies.
BODIES = {
    0xd4d0: 72, 0x1a950: 3, 0x1aa50: 11, 0xd5a0: 36,
    0xd630: 214, 0xd9d0: 344, ROOT: 7,
}
# Historical binding observations, independent of A2.1's static candidates.
BOUND = {"GetEnvironmentVariableW", "__iob_func", "strncmp", "strlen", "vfprintf"}
UNSUPPORTED = {"strchr", "fprintf", "fputc"}


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def inventory():
    with ARCHIVE.open("rb") as stream:
        blob = stream.read(425528 + 1)
    require(hashlib.sha256(blob).hexdigest() == DIGEST, "unexpected A2.1 receipts")

    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:xz") as archive:
        def read(name):
            with archive.extractfile("./analysis/Debug/" + name) as member:
                return member.read().decode()

        module = json.loads(read("inspect.out"))["modules"][0]
        records = csv.DictReader(read("inventory.tsv").splitlines(), delimiter="\t")
        rows = {int(row["rva"], 16): row for row in records}
        require(len(rows) == 28239, "Debug inventory size")
        tables = re.findall(r"ImportAddressTableRVA: (0x[0-9a-fA-F]+)", read("llvm-image.txt"))

    ends = {int(fn["begin_rva"], 16): int(fn["end_rva"], 16)
            for fn in module["exceptions"]["functions"]}
    imports = {}
    for dll, table in zip(module["imports"], tables, strict=True):
        for i, symbol in enumerate(dll["symbols"]):
            imports[int(table, 16) + 8 * i] = (dll["normalized_name"], symbol["name"])
    return rows, ends, imports


def rip(pc, row):
    assembly = row["assembly"]
    delta = int(re.search(r"\[rip \+ (0x[0-9a-f]+)\]", assembly)[1], 16)
    target = pc + int(row["size"]) + delta
    require(int(assembly.split("# ")[1].split()[0], 16) == 0x140000000 + target, hex(pc))
    return target


def decode_call(pc, rows, imports):
    row = rows[pc]
    via = ""
    if row["opcode"] == "CALL64pcrel32":
        target = int(row["ordered_targets"], 16)
        if target in BODIES:
            return target, "guest", hex(target)
        via = f"{target:#x} -> "
        pc, row = target, rows[target]
        require(row["opcode"] == "JMP64m", hex(pc))

    require(row["edge"] == "IAT", hex(pc))
    slot = rip(pc, row)
    dll, name = imports[slot]
    expected = "kernel32.dll" if name == "GetEnvironmentVariableW" else "msvcrt.dll"
    require(dll == expected and name in BOUND | UNSUPPORTED, (dll, name))
    kind = "bound" if name in BOUND else "unsupported"
    return None, kind, f"{via}{slot:#x} {dll}!{name}"


def successors(row, after):
    op = row["opcode"]
    if op == "RET64":
        return ()
    if op.startswith(("JMP_", "JCC_")):
        target = int(row["ordered_targets"], 16)
        return (target, after) if op.startswith("JCC_") else (target,)

    require(not row["edge"] or op in ("CALL64pcrel32", "CALL64m"), op)
    return (after,)


def adjust(row, rsp):
    op = row["opcode"]
    if op == "PUSH64r":
        return rsp - 8
    if op == "POP64r":
        require(row["assembly"] != "pop rsp", "RSP pivot")
        return rsp + 8

    # A continuation has its pre-CALL RSP by hypothesis. No pivots in this pin.
    dest = row["assembly"].split(" ", 1)[-1].split(",")[0]
    if dest in ("rsp", "esp", "sp", "spl"):
        require(op in ("ADD64ri8", "SUB64ri8"), "unexpected RSP write")
        delta = int(row["assembly"].split(", ")[1], 0)
        return rsp + {"ADD64ri8": delta, "SUB64ri8": -delta}[op]
    return rsp


def body(entry, end, rows):
    """Follow both branch arms and inventory even the code after a missing import."""
    offsets, edges = {}, {}
    work = [(entry, 0)]
    while work:
        pc, rsp = work.pop()
        if pc in offsets:
            require(offsets[pc] == rsp, f"RSP join at {pc:#x}")
            continue

        require(len(offsets) < BODIES[entry], f"extra step at {pc:#x}")
        row = rows[pc]
        after = pc + int(row["size"])
        require(entry <= pc < after <= end, hex(pc))
        offsets[pc] = rsp
        edges[pc] = successors(row, after)
        out = adjust(row, rsp)
        require(edges[pc] or out == 0, f"return at {pc:#x}")
        work.extend((dest, out) for dest in edges[pc])

    expected = {pc for pc, r in rows.items()
                if entry <= pc < end and r["static_candidate"] == "true"}
    require(offsets.keys() == expected and len(expected) == BODIES[entry], hex(entry))
    return offsets, edges


def walk(seeds, edges):
    work = list(seeds)
    seen = set()
    while work:
        pc = work.pop()
        if pc not in seen:
            seen.add(pc)
            work.extend(edges.get(pc, ()))
    return seen


def routes(graphs, calls):
    """Cut unsupported calls, propagating loss of every RET back to callers."""
    prefix, returning = {}, {}
    for entry, edges in graphs.items():
        forward, reverse = {}, defaultdict(list)
        for pc, targets in edges.items():
            if pc in calls:
                callee, kind, _ = calls[pc]
                if kind == "unsupported" or (callee and not returning[callee]):
                    continue
            forward[pc] = targets
            for dest in targets:
                reverse[dest].append(pc)

        prefix[entry] = walk([entry], forward)
        exits = [pc for pc, targets in edges.items() if not targets]
        returning[entry] = prefix[entry] & walk(exits, reverse)

    # A callee contributes only at sites reached in the corresponding caller set.
    def expand(sets):
        links = {fn: {calls[p][0] for p in sites if p in calls and calls[p][0]}
                 for fn, sites in sets.items()}
        return set().union(*(sets[fn] for fn in walk([ROOT], links)))

    return expand(prefix), expand(returning)


def return_sources(edges, returning, rows):
    """Walk back from mov eax, ebx. Stop at each EBX definition in this pin."""
    reverse = defaultdict(list)
    for pc in returning & edges.keys():
        for dest in edges[pc]:
            reverse[dest].append(pc)

    sources = set()
    seen = set()
    work = [0xdd7b]
    while work:
        pc = work.pop()
        if pc in seen:
            continue
        seen.add(pc)
        row = rows[pc]
        if row["opcode"] == "MOV32ri" and row["assembly"].startswith("mov ebx, "):
            sources.add(pc)
        else:
            require(reverse[pc] and not row["opcode"].startswith("CALL"), hex(pc))
            require(not re.match(r"\w+ (?:rbx|ebx|bx|bh|bl)(?:,|$)", row["assembly"]), hex(pc))
            work.extend(reverse[pc])
    return sources


def disjoint(start, size):
    return start + size <= CELL[0] or start >= CELL[1]


def write(pc, row, rsp):
    op = row["opcode"]
    if op == "PUSH64r":
        return "push", 8, rsp - 8

    width = {"MOV64mr": 8, "MOV64mi32": 8, "MOV32mr": 4, "MOV32mi": 4, "ADD32mi8": 4}[op]
    dest = row["assembly"].split("[")[1].split("]")[0]
    if dest.startswith("rip + "):
        start = rip(pc, row)
        require(disjoint(start, width), f"overlap at {pc:#x}")
        return "image", width, hex(start)
    if dest.startswith("rsp + "):
        return "stack", width, rsp + int(dest[6:], 16)

    purpose = {0xd563: "argv cycle", 0xd566: "argv anchor", 0xd84b: "longindex", 0xd85e: "flag"}
    return "indirect", width, f"[{dest}] {purpose[pc]}"


def check_stack(graphs, calls, sites):
    """Check the conditional CALL geometry separately from the measured frame verdicts."""
    # Six parser stores are downstream of the mandatory strchr. Removing its
    # continuation must disconnect them, even when all other calls fall through.
    cut = graphs[0xd630].copy()
    cut[0xd681] = ()
    before = walk([0xd630], cut)
    counts = Counter()
    for pc, (fn, kind, width, start, _) in sites.items():
        if kind != "stack":
            continue
        if 8 <= start and start + width <= 40:
            counts["home"] += 1
            continue

        if fn == 0xd630 and pc not in before:
            call = 0xd681
            counts["after"] += 1
        else:
            # Require an uninterrupted straight line to a deeper return slot.
            call = pc
            while call not in calls:
                step, = graphs[fn][call]
                require(step > call, hex(call))
                call = step
            counts["before"] += 1

        require(sites[call][3] + 8 <= start and start + width <= 0, hex(pc))
    require(counts == {"home": 6, "before": 8, "after": 6}, "stack geometry")


def ledger():
    rows, ends, imports = inventory()
    graphs, calls, sites = {}, {}, {}
    for fn in BODIES:
        offsets, graphs[fn] = body(fn, ends[fn], rows)
        for pc, rsp in offsets.items():
            row = rows[pc]
            if row["opcode"].startswith("CALL"):
                calls[pc] = decode_call(pc, rows, imports)
                _, kind, target = calls[pc]
                sites[pc] = fn, kind, 8, rsp - 8, target
            elif "W" in row["mc_effects"][:2]:
                sites[pc] = fn, *write(pc, row, rsp), "-"

    check_stack(graphs, calls, sites)
    prefix, returning = routes(graphs, calls)
    require(sum(len(v) for g in graphs.values() for v in g.values()) == 779, "local edges")
    require((len(prefix), len(returning)) == (369, 287), "import cut")
    sources = return_sources(graphs[0xd9d0], returning, rows)
    values = {pc: int(rows[pc]["assembly"].split(", ")[1], 16) for pc in sources}
    require(values == {0xdd76: 0xffffffff, 0xdda0: 1, 0xde8a: 0x3f}, "getopt_internal return")

    targets = rows[0x3beb]["ordered_targets"].split(",")
    require([i for i, target in enumerate(targets) if target == "0x3c50"] == [0x73], "size arm")

    require(Counter(v[1] for v in sites.values()) == {
        "image": 54, "stack": 20, "indirect": 4, "push": 26,
        "guest": 17, "bound": 6, "unsupported": 7,
    }, "unexpected footprint")

    for pc, (fn, kind, width, dest, target) in sorted(sites.items()):
        reach = "return-route" if pc in returning else "prefix" if pc in prefix else "beyond-stop"
        if kind not in ("image", "indirect"):
            dest = f"entry RSP {dest:+d}"
        yield hex(fn), hex(pc), rows[pc]["opcode"], kind, width, dest, target, reach


if __name__ == "__main__":
    report = list(ledger())
    output = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    output.writerow(("function", "pc", "opcode", "kind", "bytes", "destination", "call", "reach"))
    output.writerows(report)
