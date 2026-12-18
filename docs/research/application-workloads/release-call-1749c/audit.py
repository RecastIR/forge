"""Reconstruct one refusal from the pinned public receipts and #157's ledger."""

from dataclasses import replace
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import struct
import sys
import tarfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a2-rec4-guard"))
from switches import BASES, START, SWITCHES, layout, require, rip
from inventory import ARCHIVE, DIGEST, Image, hexes, records

PE = "3eb8645c604d237ea41fe2b674798933a2b6ad5c599e8ac3cf2df648601365ca"
CALL = 0x1749c


def receipts():
    with ARCHIVE.open("rb") as stream:
        blob = stream.read(425528 + 1)
    require(sha256(blob).hexdigest() == DIGEST, "A2.1 archive")
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:xz") as archive:
        def read(name):
            entry = archive.getmember("./" + name)
            require(entry.isfile() and 0 < entry.size < 500000, name)
            with archive.extractfile(entry) as data:
                return data.read().decode()

        for build in ("1", "2", "cost"):
            require(read(f"build/Release-{build}/pe.sha256").split() == [PE, "bin/qrencode.exe"],
                    "build identity")
        return (read("analysis/Release/gnu-image.txt"), read("analysis/Release/symbols.txt"),
                read("build/Release-1/qr.map"))


def imports(module, llvm, gnu, cell):
    """Check the complete descriptor domains, including null slots, by three readers."""
    iat, length = re.findall(r"^Entry c (\w+) (\w+) Import Address Table", gnu, re.M)[0]
    begin = int(iat, 16)
    end = begin + int(length, 16)
    require((begin, end) == (0x252a0, 0x25500) and cell + 8 <= begin, "aggregate IAT")
    descriptors = re.split(r"^ ([0-9a-f]{8})\s+([0-9a-f]{8}) 00000000 00000000 "
                           r"[0-9a-f]{8} ([0-9a-f]{8})\n", gnu, flags=re.M)[1:]
    require(len(descriptors) == 12 and descriptors[8:11] == ["00025028", "00000000", "00000000"],
            "descriptor terminator")
    blocks = re.findall(r"^Import \{\n(.*?)^\}", llvm, re.M | re.S)
    slots = {}
    for i, (block, dll) in enumerate(zip(blocks, module["imports"], strict=True)):
        owner, lookup, first, members = descriptors[4*i:4*i+4]
        name, = re.findall(r"DLL Name: (\S+)", members)
        names = re.findall(r"^\t[0-9a-f]+\s+\d+\s+(\S+)", members, re.M)
        require(name == dll["name"] and f"Name: {name}\n" in block and
                names == [s["name"] for s in dll["symbols"]] ==
                re.findall(r"^  Symbol: (\S+) ", block, re.M), "import names or order")
        owner, lookup, first = (int(value, 16) for value in (owner, lookup, first))
        require(owner == 0x25000 + 20*i and f"ImportLookupTableRVA: 0x{lookup:X}\n" in block
                and f"ImportAddressTableRVA: 0x{first:X}\n" in block, "IAT metadata")
        null = first + 8 * len(names)
        require(cell + 8 <= first and begin <= first < null < null + 8 <= end,
                "descriptor or terminator")
        slots.update({first + j*8: (name, symbol) for j, symbol in enumerate(names)})
        print(f"{name} descriptor={owner:x} lookup={lookup:x} n={len(names)} "
              f"symbols=[{first:x},{null:x}) null=[{null:x},{null+8:x})")
    require(len(slots) == 74 and all(symbol != "__acrt_iob_func" for _, symbol in slots.values()),
            "unexpected import")
    print(f"directory=[{begin:x},{end:x}) delay=none complete=0 overlap=0")
    return slots


def identity(row, fixups):
    require(row.op == "CALL64m" and row.after == CALL + 6 and
            row.text == "call qword ptr [rip + 0xcce]", "operand")
    cell = rip(row, BASES[0]) - BASES[0]
    require(cell == 0x18170 and [p for p in fixups if abs(p - cell) < 8] == [cell],
            "cell relocation")
    require(row.edge == "initial-iob" and row.targets == (0x16cc0,), "measured initializer")
    return cell, row.targets[0]


def location(module, llvm, gnu, symbols, link, cell, target):
    data, = (s for s in module["sections"] if s["name"] == ".data")
    start = int(data["rva"], 16)
    offset = data["file_offset"] + cell - start
    desc, = (s for s in llvm.split("  Section {") if "Name: .data " in s)
    require(start == 0x18000 and data["virtual_size"] == 0x180 and data["permissions"] == "rw-"
            and data["raw_size"] == 512 and offset == 0x17770 and cell % 8 == 0
            and start <= cell <= start + min(data["virtual_size"], data["raw_size"]) - 8
            and "Characteristics [ (0xC0000040)" in desc, "data extent")
    require("[18170] DIR64" in gnu and "Type: DIR64\n    Address: 0x18170\n" in llvm,
            "independent relocation records")
    for index, addr, length in re.findall(r"^Entry (\w) (\w+) (\w+) ", gnu, re.M):
        lo, size = int(addr, 16), int(length, 16)
        require(size == 0 or (index != "4" and (cell + 8 <= lo or lo + size <= cell)),
                "PE directory")
    require(all(int(fn["end_rva"], 16) <= cell or int(fn["begin_rva"], 16) >= cell + 8
                for fn in module["exceptions"]["functions"]), "code alias")
    for rva, kind, symbol in [(cell, "D", "__imp___acrt_iob_func"), (target, "T", "__acrt_iob_func"),
                              (0x17208, "T", "__iob_func"), (0x25350, "I", "__imp___iob_func")]:
        require(f"{BASES[0]+rva:016x} {kind} {symbol}" in symbols.splitlines(), symbol)
    for section, rva in (("text", target), ("data", cell), ("xdata", 0x1fb84)):
        require(re.search(rf"^ \.{section}\s+0x{BASES[0]+rva:016x}\s+0x\w+ .*"
                          r"libmsvcrt\.a\(lib64_libmsvcrt_common_a-acrt_iob_func\.o\)$",
                          link, re.M), "archive member")
    require(re.search(r"^ \.pdata\s+0x000000014001eb4c\s+0xc .*acrt_iob_func\.o\)$", link, re.M),
            "object contribution")
    print(f".data=[{start:x},{start+data['virtual_size']:x}) file=[{offset:x},{offset+8:x}) "
          f"DIR64={cell:x} initial-rva={target:x} end=16cdf unwind=1fb84")


def entry(module, llvm, gnu, fields, target):
    table = module["exceptions"]
    (index, record), = ((i, fn) for i, fn in enumerate(table["functions"])
                        if int(fn["begin_rva"], 16) == target)
    pdata = int(table["directory_rva"], 16) + 12 * index
    require((index, pdata) == (239, 0x1eb34) and record["end_rva"] == "0x16cdf"
            and record["unwind_info_rva"] == "0x1fb84", "final function record")
    require(re.search(r"14001eb34:\s+0000000140016cc0 0000000140016cdf 000000014001fb84", gnu),
            "final exception table")
    info, = (s for s in llvm.split("  RuntimeFunction {") if "StartAddress: __acrt_iob_func " in s)
    require(all(token in info for token in ("(0x140016CC0)", "(0x140016CDF)", "(0x14001FB84)",
                                           "Flags [ (0x0)", "UnwindCodeCount: 2",
                                           "ALLOC_SMALL size=32", "PUSH_NONVOL reg=RBX")),
            "unwind record")
    writes = [(p, 8) for p in fields] + [(0x23e0c, 4), (0x252a0, 0x260)]
    for name, lo, size, rights in ((".text", target, 31, "r-x"), (".pdata", pdata, 12, "r--"),
                                   (".xdata", 0x1fb84, 8, "r--")):
        section, = (s for s in module["sections"] if s["name"] == name)
        start = int(section["rva"], 16)
        require(section["permissions"] == rights and start <= lo and
                lo + size <= start + min(section["virtual_size"], section["raw_size"]) and
                all(lo + size <= p or p + n <= lo for p, n in writes), "unstable range")
    print(f".pdata object contribution=1eb4c final={pdata:x} index={index} unwind-bytes=8")


def semantics(rows, slots, target):
    body = []
    pc = target
    while pc < 0x16cdf:
        step = rows[pc]
        require(pc < step.after <= 0x16cdf, "function coverage")
        body.append(step.text)
        pc = step.after
    require(body == ["push rbx", "sub rsp, 0x20", "mov ebx, ecx", "call 0x140017208 <__iob_func>",
                     "mov ecx, ebx", "lea rdx, [rcx + 2*rcx]", "shl rdx, 0x4", "add rax, rdx",
                     "add rsp, 0x20", "pop rbx", "ret"], "wrapper instructions")
    for call, thunk, slot, name in ((0x16cc7, 0x17208, 0x25350, "__iob_func"),
                                    (0x17484, 0x17268, 0x253c8, "atoi")):
        require(rows[call].op == "CALL64pcrel32" and rows[call].targets == (thunk,)
                and rows[thunk].op == "JMP64m" and rows[thunk].rip == slot
                and slots[slot] == ("msvcrt.dll", name), "nested or preceding call")
    require(rows[0x17493].text == "mov ecx, 0x2" and rows[0x17498].text ==
            "mov dword ptr [rsp + 0x38], eax" and rows[0x17489].rip == 0x237c8,
            "site setup")
    print("guest 16cc0 -> 16cc7 -> 17208 -> msvcrt.dll!__iob_func@25350 "
          "successful delta=2*3*16=96")


def checkpoint(rows, ledger, base):
    header = f"candidate at {base:#x} settled pass 2 of 2 caller 0x17400"
    section, = (block.splitlines() for block in ledger.split("\n\n") if block.startswith(header))
    require(section[2] == "first refusal 0x1749c CALL64m block 0x17493 slot 0x18170"
            and section[-1] == "saved bound 13 final 13 published 0/13", "settled ledger")
    for i, (site, spec) in enumerate(SWITCHES.items()):
        destinations = rows[site].targets
        offsets = b"".join(struct.pack("<i", dest - spec.table) for dest in destinations)
        addresses = b"".join(struct.pack("<Q", base + dest) for dest in destinations)
        require(section[3+i] == f"{site:#x} {len(destinations)}/{len(set(destinations))} "
                f"checked+partitioned rel32 {sha256(offsets).hexdigest()} VA "
                f"{sha256(addresses).hexdigest()}", "switch digest")
    return {int(line.split()[1], 16) for line in section[7:-1]}


def chain(pred):
    pc = CALL
    path = []
    while pc != 0x17458:
        require(len(pred[pc]) == 1, "non-unique tail")
        pc, = pred[pc]
        require(pc != CALL and pc not in path, "tail cycle")
        path.append(pc)
    require(len(path) == 17 and path[:6] == [0x17498, 0x17493, 0x17491, 0x1748f, 0x17489, 0x17484],
            "tail length or setup")
    return path


def slice_counts(pred, first_only=False):
    todo, seen, edges = [CALL], set(), []
    while todo:
        dest = todo.pop()
        if dest in seen:
            continue
        seen.add(dest)
        for src in pred[dest]:
            if first_only and dest == 0x17448 and src != 0x17442:
                continue
            todo.append(src)
            edges.append((src, dest))
    require(START in seen, "no route from main")
    return seen, (len(seen), len(edges), len(set(edges)))


def fingerprint(pred):
    """Canonicalize by destination then source. Preserve repeated predecessors."""
    positions, _ = slice_counts(pred)
    text = "".join(f"{pc:x} {hexes(sorted(pred[pc]))}\n" for pc in sorted(positions))
    return sha256(text.encode("ascii")).hexdigest()


def obligations(image, positions, saved):
    """Count listed operations. Neither store labels nor a returning edge prove effects."""
    rows = image.rows
    writes = {p for p in positions if rows[p].writes}
    pushes = {p for p in writes if rows[p].op == "PUSH64r"}
    stack = {p for p in writes if re.match(r"mov [dq]word ptr \[rsp \+ ", rows[p].text)}
    fixed = writes - stack - pushes
    require(len(pushes) == 8 and stack == {0x1743a, 0x17448, 0x17498, 0x174d8}
            and len(fixed) == 28, "write inventory")
    for pc in fixed:
        r = rows[pc]
        require(r.op in ("MOV32mi", "MOV32mr") and r.rip is not None and
                0 <= r.rip <= 475136 - 4 and (r.rip + 4 <= 0x18170 or 0x18178 <= r.rip),
                "unclassified or overlapping fixed write")
    earlier = {p for p in positions if rows[p].op.startswith("CALL")} - {CALL}
    imports = {p for p in earlier if rows[p].targets == (0x17268,)}
    registers = {p for p in earlier if rows[p].op == "CALL64r"}
    guest = earlier - imports - registers
    require(len(imports) == 4 and registers == saved | {0x174dd} and rows[0x174d1].rip == 0x253b0
            and {p: rows[p].targets for p in guest} ==
            {0x17435: (0x8750,), 0x17458: (0xa2a0,), 0x17625: (0x1560,), 0x176c0: (0x1560,)},
            "earlier call inventory")
    print(f"listed writes pushes={len(pushes)} stack={hexes(sorted(stack))} "
          f"disjoint-RIP-dwords={len(fixed)}")
    print(f"earlier call sites atoi={len(imports)} register={len(registers)} "
          f"guest={hexes(sorted(guest))}")


def prefix(image, saved):
    rows = image.rows
    graph, pred = image.graph(START)
    require(len(graph) == 623 and sum(map(len, graph.values())) == 821
            and not image.frontiers[START], "survey graph")
    path = chain(pred)
    cases = [i for i, pc in enumerate(rows[0x17478].targets) if pc == 0x1747a]
    require(cases == [118] and rows[0x17491].text.startswith("jns ") and
            graph[0x17491] == (0x17448, 0x17493), "case or arm")
    require(rows[0x17458].targets == (0xa2a0,) and rows[0x17435].targets == (0x8750,)
            and [int(x, 16) - image.base for x in image.tls] == [0x87b0, 0x8780], "origins")
    print(f"unique predecessors through guest call ({len(path)}) {hexes(path)}")
    print("switch case=118 JNS=fallthrough earlier-guests=17458,17435 TLS=87b0,8780")
    first, short = slice_counts(pred, True)
    all_paths, full = slice_counts(pred)
    require(short == (43, 42, 42) and full == (240, 276, 272) and len(saved) == 13
            and rows[CALL].after not in all_paths
            and not first & saved and saved <= all_paths and {0x17435, 0x17458} <= first
            and set(SWITCHES) & all_paths == {0x17478, 0x175d2}, "reverse slice")
    print(f"main model positions/edges/unique first-only={short} all={full} "
          f"loop-head-arrivals={len(pred[0x17448])} saved-sites-in-slice={len(saved)}")
    print("predecessor SHA-256", fingerprint(pred))
    arms = [[q for q in graph[jump] if q in all_paths] for jump in SWITCHES]
    counts = [(len(group), len(set(group))) for group in arms]
    require(counts == [(17, 17), (8, 4), (0, 0)], "incoming switch edges")
    print(f"switch edges in slice ordered/distinct={counts} own-continuation=absent")
    obligations(image, all_paths, saved)
    return pred


def reproduce(pred):
    """Rebuild the unabridged observer streams using only the five public header rows per base."""
    first, second, costs = (HERE / "checkpoint.txt").read_text().strip().split("\n\n")
    hashes = {}
    for line in costs.splitlines()[1:]:
        profile, address, elapsed, peak, digest = line.split()
        require(0 < float(elapsed) < 30 and int(peak) > 0, "observer limits")
        key = (profile, int(address, 16))
        require(key not in hashes, "duplicate receipt")
        hashes[key] = digest

    expected = f"prefix positions/edges/unique={slice_counts(pred)[1]} sha256={fingerprint(pred)}"
    for base, header in zip(BASES, (first, second), strict=True):
        *lines, summary = header.splitlines()
        require(len(lines) == 5 and lines[0].endswith(f"base {base:#x}") and summary == expected,
                "summary mismatch")
        # The native index is built in increasing block order. The observer
        # emits positions in depth-first order with the last source first.
        seen, todo = set(), [CALL]
        while todo:
            pc = todo.pop()
            if pc in seen:
                continue
            seen.add(pc)
            sources = sorted(pred[pc])
            lines.append("pred " + " ".join(map(hex, (pc, *sources))))
            todo.extend(sources)
        digest = sha256(("\n".join(lines) + "\n").encode("ascii")).hexdigest()
        for profile in ("focus", "san"):
            require(hashes.pop((profile, base)) == digest, "full observer hash")
        print(f"reconstructed {base:#x} lines={len(lines)} focus=san sha256={digest}")
    require(not hashes, "extra receipts")


def challenges(row, fields, pred, rows, ledger):
    def reject(action):
        try:
            action()
        except ValueError:
            return
        raise RuntimeError("mutation accepted")

    reject(lambda: identity(replace(row, after=row.after + 1), fields))
    reject(lambda: identity(replace(row, targets=(0x16cc1,)), fields))
    reject(lambda: identity(row, [p for p in fields if p != row.rip]))
    reject(lambda: identity(row, [*fields, row.rip + 7]))
    reject(lambda: chain({**pred, CALL: (*pred[CALL], START)}))
    altered = replace(rows[0x17478], targets=rows[0x17478].targets[::-1])
    reject(lambda: checkpoint({**rows, 0x17478: altered}, ledger, BASES[0]))
    print("rejected mutations=6 next-PC target missing-fixup overlapping-fixup new-edge case-order")


def main():
    pin = HERE.parents[3] / "tests/differential/workloads/qrencode/images.json"
    require(json.loads(pin.read_bytes())["Release"] == {"bytes": 483138, "sha256": PE}, "pin")
    gnu, symbols, link = receipts()
    image = Image("Release")
    module, llvm, _ = records("Release")
    layout(image, module, llvm)
    rows = image.rows
    fields = [int(e["rva"], 16) for block in module["relocations"]
              for e in block["entries"] if e["type"] == 10]
    cell, target = identity(rows[CALL], fields)
    print(f"public build pins=3 sha256={PE} rows={len(rows)} DIR64={len(fields)}")
    slots = imports(module, llvm, gnu, cell)
    location(module, llvm, gnu, symbols, link, cell, target)
    entry(module, llvm, gnu, fields, target)
    semantics(rows, slots, target)
    ledger = (HERE.parent / "a2-rec5-release" / "ledger.txt").read_text()
    require(sha256(ledger.encode()).hexdigest() ==
            "f978646d932905477a695767f852dd91daff03f0699d2d5cff414cd8d1aa9b76", "#157 ledger")
    saved = []
    for base in BASES:
        saved.append(checkpoint(rows, ledger, base))
        print(f"base={base:#x} pc={base+CALL:#x} next={base+rows[CALL].after:#x} "
              f"read={rip(rows[CALL], base):#x} projected-initial={base+target:#x} ledger=3/3")
    require(saved[0] == saved[1], "different sites")
    pred = prefix(image, saved[0])
    reproduce(pred)
    challenges(rows[CALL], fields, pred, rows, ledger)


if __name__ == "__main__":
    main()
