"""Check two PE-entry traces against the frozen PEs, without executing either image."""
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import struct
import subprocess
import sys

PREVIOUS = Path(__file__).resolve().parent.parent / "a2-rec1"
prior = runpy.run_path(str(PREVIOUS / "verify.py"))
require = prior["require"]
# GNU instruction locations reviewed in Debug. The first is the switch in main.
COMPARISONS = (0x3d15, 0x360c, 0x33a6, 0x7528, 0x75e0, 0x7aed, 0x3934)


def relative(instruction, rva, prefix):
    require(instruction[:-4] == bytes.fromhex(prefix), f"unexpected operand at {rva:#x}")
    return rva + len(instruction) + struct.unpack("<i", instruction[-4:])[0]


def inspect_debug(tree, base):
    data = (tree / "bin/qrencode.exe").read_bytes()
    pe = prior["Layout"](data)
    asm = {}
    for line in (tree / "gnu-asm.txt").read_text().splitlines():
        match = re.match(r"^\s*([0-9a-f]+):\t([0-9a-f ]+)\t", line)
        if match:
            rva = int(match[1], 16) - base
            raw = bytes.fromhex(match[2])
            start = pe.file_offset(rva)
            require(raw and data[start:start+len(raw)] == raw, "GNU bytes differ from Debug")
            asm[rva] = raw

    directory, size = pe.directory(3)
    pos = pe.file_offset(directory)
    functions = list(struct.iter_unpack("<III", data[pos:pos+size]))

    def owner(site):
        (bounds,) = [(begin, end) for begin, end, _ in functions if begin <= site < end]
        return bounds

    # Check the first new diagnostic independently through the CALL and import thunk.
    thunk = relative(asm[0x3c5d], 0x3c5d, "e8")
    slot = relative(asm[thunk], thunk, "ff 25")
    require(slot == pe.imported_slots()["msvcrt.dll", "atoi"], "wrong import slot")

    tables = []
    for cmp in COMPARISONS:
        require(len(asm[cmp]) == 3 and asm[cmp][:2] == b"\x83\xf8", "expected CMP EAX, imm8")
        count = 1 + struct.unpack("<b", asm[cmp][2:])[0]
        guard = cmp + 3
        branch = asm[guard]
        require(count > 0 and ((len(branch) == 2 and branch[0] == 0x77) or
                               (len(branch) == 6 and branch[:2] == b"\x0f\x87")), "unsigned bound")
        copy = guard + len(branch)
        default = copy + int.from_bytes(branch[1:] if len(branch) == 2 else branch[2:],
                                        "little", signed=True)
        first = copy + 10
        load = first + 7
        second = load + 5
        jump = second + 10
        for site, encoding in [(copy, "89 c0"), (copy+2, "48 8d 14 85 00 00 00 00"),
                               (load, "8b 04 02"), (load+3, "48 98"),
                               (second+7, "48 01 d0"), (jump, "ff e0")]:
            require(asm[site] == bytes.fromhex(encoding), f"dispatch changed at {site:#x}")
        table = relative(asm[first], first, "48 8d 05")
        require(table == relative(asm[second], second, "48 8d 15"), "LEAs disagree")
        stop = table + 4 * count
        header = pe.section_header(table)
        flags = pe.u32(header + 36)
        offset = pe.file_offset(table)
        require(flags & 0xe0000000 == 0x40000000 and pe.section_header(stop-1) == header and
                pe.file_offset(stop-1) == offset + 4 * count - 1, "table storage")
        require(not any(site < stop and site+8 > table for site in pe.dir64_fields()), "fixup")
        words = struct.unpack_from(f"<{count}i", data, offset)
        targets = [table + word for word in words]
        begin, end = owner(jump)
        for target in {cmp, default, *targets}:
            require(target in asm and owner(target) == (begin, end) and
                    pe.u32(pe.section_header(target)+36) & 0x20000000, "target or owner")
        tables.append([begin, jump, cmp, guard, load, table, *targets])
        if cmp == COMPARISONS[0]:
            inventory = dict(function=hex(begin), end_exclusive=hex(end), compare=hex(cmp),
                             guard=hex(guard), default=hex(default), block=hex(copy),
                             bases=[hex(first), hex(second)], load=hex(load), jump=hex(jump),
                             table=hex(table), end_rva_exclusive=hex(stop),
                             file_span=[hex(offset), hex(offset + 4*count)],
                             section=data[header:header+8].rstrip(b"\0").decode(), flags=hex(flags),
                             count=count, distinct=len(set(targets)),
                             slots_by_target={hex(t): [i for i, dest in enumerate(targets) if dest == t]
                                              for t in sorted(set(targets))},
                             ordered_columns=["index", "signed_rel32", "target_rva"],
                             ordered=[[i, word, hex(targets[i])] for i, word in enumerate(words)])
    return tables, inventory, thunk, slot


def trace(exe, image, bases, failure, expected, main_validated):
    streams = []
    for base in bases:
        proc = subprocess.run([exe, image, hex(base)], timeout=30, capture_output=True, text=True)
        require(proc.returncode == 1 and proc.stderr.strip() == failure["code"] + " " +
                failure["message"], "trace disagrees with executable admission")
        streams.append(proc.stdout)
    require(streams[0] == streams[1], "rebasing changed the trace")
    events = streams[0].splitlines()
    tables = [list(map(int, line.split()[1:])) for line in events if line.startswith("table ")]
    require(tables == expected, "ordered dispatch reads differ from the PE")
    validated = [int(line.split()[1]) for line in events if line.startswith("validated ")]
    require((expected[0][0] in validated) == main_validated, "main guard validation changed")
    return dict(trace_sha256=sha256(streams[0].encode()).hexdigest(),
                reads=[dict(jump=hex(row[1]), table=hex(row[5]), count=len(row)-6,
                            distinct=len(set(row[6:]))) for row in tables],
                validated_guards=list(map(hex, validated)))


def verify(before, after, images, evidence):
    result = {}
    for config in ("Debug", "Release"):
        tree = images / (config + "-1")
        # Reuse the original hash check and independent option-switch inventory.
        base, header, _, targets = prior["independent"](tree, config)
        bases = [base, base + 0x3210000]
        first = [header + targets]
        extra = []
        if config == "Debug":
            extra, inventory, thunk, slot = inspect_debug(tree, base)
            result["second_switch"] = inventory
        records = dict(guest_bases=list(map(hex, bases)))
        for stage, exe in (("base", before), ("candidate", after)):
            name = config + ".jsonl"
            raw = (evidence / stage / name).read_bytes().splitlines()[0]
            failure = json.loads(raw)
            changed = config == "Debug" and stage == "candidate"
            if changed:
                ctx = failure["context"]
                require(failure["code"] == "LIFT_UNSUPPORTED_CONTROL_FLOW" and
                        ctx["instruction_rva"] == "0x3c5d" and ctx["branch_target"] == thunk and
                        ctx["iat_slot_rva"] == hex(slot) and ctx["import_dll"] == "msvcrt.dll" and
                        ctx["import_symbol"] == "atoi" and not ctx["recovery_complete"], "Debug stop")
            else:
                require(raw == (PREVIOUS / "evidence/both" / name).read_bytes().splitlines()[0],
                        f"{stage} {config} diagnostic changed")
            records[stage] = trace(exe, tree / "bin/qrencode.exe", bases, failure,
                                   first + extra if changed else first, changed)
        result[config] = records
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("usage: verify.py BASE_TRACE CANDIDATE_TRACE IMAGES EVIDENCE")
    verify(*map(Path, sys.argv[1:]))
