"""Reconcile selected Forge steps with an independent direct-edge walk and both disassemblers."""
import argparse
import csv
import json
from pathlib import Path
import re
import struct
import sys


def disassembly(text, base):
    result = {}
    for line in text.splitlines():
        match = re.match(r"\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )+)\s*(.+)", line)
        if match:
            address, encoded, instruction = match.groups()
            result[int(address, 16) - base] = (bytes.fromhex(encoded), " ".join(instruction.split()))
    return result


def compare_image(module, report, base):
    def check(actual, expected, field):
        if actual != expected:
            raise ValueError(f"Forge/LLVM disagreement in {field}: {actual!r} != {expected!r}")

    def number(text, key):
        return int(re.search(rf"^\s*{key}: (\w+)", text, re.M)[1], 0)

    check(number(report, "ImageBase"), base, "image base")
    check(number(report, "AddressOfEntryPoint"), int(module["entry_point_rva"], 16), "entry")
    sections = re.findall(r"^  Section \{(.*?)^  \}", report, re.M | re.S)
    check(len(sections), len(module["sections"]), "section count")
    for text, section in zip(sections, module["sections"]):
        check(re.search(r"Name: (\S+)", text)[1], section["name"], "section name")
        for key, expected in (("VirtualAddress", int(section["rva"], 16)),
                              ("VirtualSize", section["virtual_size"]), ("RawDataSize", section["raw_size"]),
                              ("PointerToRawData", section["file_offset"])):
            check(number(text, key), expected, key)
        bits = ("READ", "WRITE", "EXECUTE")
        check("".join(c if "IMAGE_SCN_MEM_" + bit in text else "-" for c, bit in zip("rwx", bits)),
              section["permissions"], "permissions")
    imports = [(re.search(r"Name: (\S+)", part)[1], re.findall(r"Symbol: (\S+) ", part))
               for part in re.findall(r"^Import \{(.*?)^\}", report, re.M | re.S)]
    check(imports, [(item["name"], [symbol["name"] for symbol in item["symbols"]])
                    for item in module["imports"]], "imports")
    exports = [(number(part, "Ordinal"), re.search(r"Name: (\S+)", part)[1], number(part, "RVA"))
               for part in re.findall(r"^Export \{(.*?)^\}", report, re.M | re.S)]
    check(exports, [(entry["ordinal"], entry["names"][0], int(entry["rva"], 16))
                    for entry in module["exports"]], "exports")
    relocations = [(kind, int(address, 16)) for kind, address in
                   re.findall(r"Type: (DIR64|ABSOLUTE)\n    Address: (\w+)", report)]
    check(relocations, [({10: "DIR64", 0: "ABSOLUTE"}[r["type"]], int(r["rva"], 16))
                        for block in module["relocations"] for r in block["entries"]], "relocations")
    ranges = [tuple(int(value, 16) - base for value in row) for row in re.findall(
        r"StartAddress: [^\n]*\((0x\w+)\)\n    EndAddress: [^\n]*\((0x\w+)\)\n    UnwindInfoAddress: [^\n]*\((0x\w+)\)", report)]
    check(ranges, [tuple(int(row[k], 16) for k in ("begin_rva", "end_rva", "unwind_info_rva"))
                   for row in module["exceptions"]["functions"]], "runtime function and unwind RVAs")
    for key, field in (("StartAddressOfRawData", "raw_data_start_va"), ("EndAddressOfRawData", "raw_data_end_va"),
                       ("AddressOfIndex", "index_va"), ("AddressOfCallBacks", "callbacks_va")):
        check(number(report, key), int(module["tls"][field], 16), key)


def inventory(tree, corpus):
    image = (tree / "bin/a1_adler32.exe").read_bytes()
    module, = json.loads((tree / "forge-inspect.json").read_text())["modules"]
    base = int(module["image_base_va"], 16)
    compare_image(module, (tree / "llvm-image.txt").read_text(), base)

    def file_offset(rva, size):
        for section in module["sections"]:
            delta = rva - int(section["rva"], 16)
            if 0 <= delta and delta + size <= min(section["raw_size"], section["virtual_size"]):
                return section["file_offset"] + delta
        raise ValueError(f"unbacked RVA {rva:#x}")

    symbols = dict((name, int(va, 16) - base) for va, name in re.findall(
        r"^([\da-f]+) [TR] (a1_cases|a1_adler32_case|adler32_z)$",
        (tree / "symbols.txt").read_text(), re.M))
    patterns = ["zero", "high", "alternating", "incremental", "random"]
    for case in corpus["cases"]:
        off = file_offset(symbols["a1_cases"] + 16 * case["id"], 16)
        if struct.unpack_from("<4I", image, off) != (case["length"], case["seed"],
                max(1, case["chunks"][0]), patterns.index(case["pattern"])):
            raise ValueError(f"linked case {case['id']} differs from corpus")
    export, = module["exports"]
    if export["names"] != ["a1_adler32_case"] or int(export["rva"], 16) != symbols["a1_adler32_case"]:
        raise ValueError("selected export differs from symbol table")
    gnu = {}
    for name in ("a1_adler32_case", "adler32_z"):
        gnu.update(disassembly((tree / (name + ".asm")).read_text(), base))
    llvm = disassembly((tree / "llvm-disasm.txt").read_text(), base)
    known = {}
    recovery = (tree / "recovery.txt").read_text().splitlines()
    if recovery[-2:] != ["root-imports 0", "checked pair pre-emission analysis passed"]:
        raise ValueError("incomplete selected-root recovery or pre-emission receipt")
    blocks = {}
    for line in recovery:
        fields = line.split()
        if fields[0] == "function":
            function = int(fields[1], 16)
        if fields[0] == "block":
            block = int(fields[1], 16)
            blocks[block] = ([], [int(value, 16) for value in fields[2:]])
        if fields[0] == "step":
            address = int(fields[1], 16)
            if address in known:
                raise ValueError("duplicate Forge instruction")
            known[address] = (function, fields[2], fields[3])
            blocks[block][0].append(address)
    ranges = {int(f["start_rva"], 16): int(f["end_rva"], 16)
              for f in json.loads((tree / "forge-functions.json").read_text())["functions"]}
    pending = [(symbols["a1_adler32_case"], symbols["a1_adler32_case"])]
    visited = {}
    while pending:
        rva, entry = pending.pop()
        if rva in visited:
            if visited[rva][0] != entry:
                raise ValueError("conflicting function owner")
            continue
        encoded, instruction = gnu[rva]
        off = file_offset(rva, len(encoded))
        if not (entry <= rva < rva + len(encoded) <= ranges[entry] and
                image[off:off + len(encoded)] == encoded == llvm[rva][0]):
            raise ValueError(f"invalid range or decoder disagreement at {rva:#x}")
        op, *args = instruction.split()
        edges = []
        if op.startswith("j") or op == "call":
            target = int(args[0], 16) - base
            edges.append((target, target if op == "call" else entry))
        if op not in ("jmp", "ret"):
            edges.append((rva + len(encoded), entry))
        pending.extend(edges)
        visited[rva] = (entry, off, encoded, instruction, edges)
    if set(visited) != set(known):
        raise ValueError("independent reachable instruction set differs from Forge")
    for steps, successors in blocks.values():
        last = visited[steps[-1]]
        if [address for address, owner in last[-1] if owner == last[0]] != successors:
            raise ValueError(f"independent block edges differ at {steps[-1]:#x}")
    for rva, (entry, off, encoded, instruction, edges) in sorted(visited.items()):
        owner, opcode, route = known[rva]
        if owner != entry:
            raise ValueError(f"owner disagreement at {rva:#x}")
        yield (hex(entry), hex(rva), hex(off), encoded.hex(), opcode, route, instruction,
               " ".join(hex(target) for target, _ in edges) or "-")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path)
    parser.add_argument("corpus", type=Path)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    writer.writerow(("function_rva", "rva", "file_offset", "bytes", "llvm_opcode",
                     "forge_classifier", "intel_operands", "static_successors_or_call_and_continuation"))
    writer.writerows(inventory(args.tree, json.loads(args.corpus.read_text())))
