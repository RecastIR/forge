"""Replay the hash-bound application observations. No guest execution or native publication."""
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
previous = runpy.run_path(str(HERE.parent / "a2-rec2a/verify.py"))
require = previous["require"]
prior = previous["prior"]


def release(tree, base, header, end, options):
    data = (tree / "bin/qrencode.exe").read_bytes()
    pe = prior["Layout"](data)
    begin = header[0]
    cursor = begin
    asm = {}
    for line in (tree / "gnu-asm.txt").read_text().splitlines():
        row = re.match(r"^\s*([0-9a-f]+):\t([0-9a-f ]+)\t", line)
        if row and begin <= (pc := int(row[1], 16) - base) < end:
            raw = bytes.fromhex(row[2])
            offset = pe.file_offset(pc)
            require(pc == cursor and raw and data[offset:offset+len(raw)] == raw, hex(pc))
            asm[pc] = raw
            cursor += len(raw)
    require(cursor == end == 0x17f5a, "main extent")

    def relative(pc, prefix):
        return previous["relative"](asm[pc], pc, prefix)

    # Compare the PE unwind record to eight PUSHes followed by SUB RSP, imm8.
    directory, length = pe.directory(3)
    offset = pe.file_offset(directory)
    (unwind,) = [u for a, b, u in struct.iter_unpack("<III", data[offset:offset+length])
                 if a <= begin < b]
    pos = pe.file_offset(unwind)
    require(data[pos:pos+22] == bytes.fromhex("01100900 10a2 0c30 0b60 0a70 0950 08c0 06d0 04e0 02f0"),
            "unwind codes")
    require(b"".join(list(asm.values())[:9]) == bytes.fromhex("4157415641554154555756534883ec58"),
            "stack prologue")
    frame = 8 * 8 + asm[begin+12][-1]
    require(frame == 8 * 8 + 8 * (1 + (data[pos+5] >> 4)), "unwind allocation")

    # Decode direct jumps and the three indexed transfers over the entire interval.
    incoming = []
    indirect = []
    for pc, raw in asm.items():
        if raw == b"\xff\xe0":
            indirect.append(pc)
        elif raw[0] in (0xeb, 0xe9, 0xe8) or 0x70 <= raw[0] <= 0x7f or (
                raw[0] == 0x0f and 0x80 <= raw[1] <= 0x8f):
            dest = pc + len(raw) + int.from_bytes(raw[2 if raw[0] == 0x0f else 1:], "little", signed=True)
            if 0x174c0 <= dest < 0x174e7 or 0x178eb <= dest < 0x17903:
                incoming.append([hex(pc), hex(dest)])
    require(incoming == [["0x174e1", "0x178eb"]] and indirect == [0x17478, 0x175d2, 0x178e9],
            "incoming transfers")
    require(asm[0x175b9] == b"\x3c\x29" and asm[0x178c8] == bytes.fromhex("833dd5be00000d")
            and all(asm[r][:2] == b"\x0f\x87" for r in [0x175bb, 0x178cf]), "secondary bounds")
    tables = [(header[5], options)]
    for lea, cmp in [(0x175c1, 0x175b9), (0x178db, 0x178c8)]:
        table = relative(lea, "48 8d 15")
        n = 1 + asm[cmp][-1]
        offsets = struct.unpack_from(f"<{n}i", data, pe.file_offset(table))
        tables.append((table, [table + delta for delta in offsets]))
    require(asm[0x175c8] == bytes.fromhex("0fb6c0") and
            asm[0x175cb] == asm[0x178e2] == bytes.fromhex("48630482") and
            asm[0x175cf] == asm[0x178e6] == bytes.fromhex("4801d0"), "indexed jumps")
    table_rows = []
    for jump, (table, targets) in zip(indirect, tables, strict=True):
        require(set(targets) <= asm.keys(), "table target boundary")
        entries = [[i, hex(t)] for i, t in enumerate(targets)
                   if 0x174c0 <= t < 0x174e7 or 0x178eb <= t < 0x17903]
        require(entries == ([[116, "0x174c0"]] if jump == header[1] else []), "table bypass")
        table_rows.append(dict(jump=hex(jump), table=hex(table), count=len(targets),
                               distinct=len(set(targets)), into_windows=entries))

    imports = pe.imported_slots()
    thunk = relative(0x174bb, "e8")
    start = pe.file_offset(thunk)
    require(previous["relative"](data[start:start+6], thunk, "ff 25") ==
            imports["msvcrt.dll", "exit"], "preceding exit")
    slot = relative(0x174d1, "48 8b 05")
    require(slot == imports["msvcrt.dll", "_stricmp"] == 0x253b0, "IAT identity")
    require(relative(0x174c0, "48 8b 05") == relative(0x178eb, "48 8b 05") == 0x1d3e0 and
            relative(0x174c7, "48 8d 15") == 0x1ac60 and relative(0x178f2, "48 8d 15") == 0x1ac66,
            "argument setup")
    require(asm[0x174ce] == asm[0x178f9] == b"\x48\x8b\x08" and
            asm[0x174d8] == bytes.fromhex("4889442438") and asm[0x174df] == b"\x85\xc0" and
            relative(0x174e1, "0f 85") == 0x178eb and relative(0x174f1, "e9") == 0x17448,
            "save and return-dependent edge")
    calls = [pc for pc, raw in asm.items() if raw == b"\xff\xd0"]
    require(len(calls) == 14 and calls[:2] == [0x174dd, 0x17901] and
            all(asm[pc-5] == bytes.fromhex("488b442438") for pc in calls[1:]), "reload sites")
    stored = asm[0x174d8][-1] - frame
    return dict(begin=hex(begin), end_exclusive=hex(end), unwind=hex(unwind), instructions=len(asm),
                frame_bytes=frame, slot_from_entry_rsp=[stored, stored+8], iat=hex(slot),
                direct_incoming=incoming, tables=table_rows, rax_calls=list(map(hex, calls)))


def inspect(base_tools, candidate, images, records):
    evidence = {}
    for config in ("Debug", "Release"):
        tree = images / (config + "-1")
        base, header, end, targets = prior["independent"](tree, config)
        bases = [base, base + 0x3210000]
        expected = [header + targets]
        debug = config == "Debug"
        if debug:
            extra, _, thunk, atoi = previous["inspect_debug"](tree, base)
            expected.extend(extra)
        else:
            evidence["release_inventory"] = release(tree, base, header, end, targets)

        traces = []
        for stage, tools in (("base", base_tools), ("candidate", candidate)):
            name = config + ".jsonl"
            raw, profile = (records / stage / name).read_bytes().splitlines()
            require(raw == (HERE.parent / "a2-rec2a/evidence/candidate" / name).read_bytes().splitlines()[0],
                    f"diagnostic drift at {stage} {config}")
            failure = json.loads(raw)
            ctx = failure["context"]
            require(ctx["entry_rva"] == "0x14d0" and ctx["entry_recovered"] and
                    not ctx["recovery_complete"] and json.loads(profile)["counts"]["recovered_functions"] is None,
                    "partial graph")
            traces.append(previous["trace"](tools / "qr_trace", tree / "bin/qrencode.exe",
                                             bases, failure, expected, debug))
        require(traces[0] == traces[1], "table trace drift")
        events = []
        for address in bases:
            probe = subprocess.run([candidate / "import_trace", tree / "bin/qrencode.exe", hex(address)],
                                   text=True, capture_output=True, timeout=30)
            require(probe.returncode == 1 and probe.stderr.strip() == failure["code"] + " " +
                    failure["message"], "import probe drift")
            events.append(probe.stdout.splitlines())
        require(events[0] == events[1], "rebased import drift")
        if debug:
            require(ctx["branch_target"] == thunk and ctx["iat_slot_rva"] == hex(atoi)
                    and ctx["import_symbol"] == "atoi", "Debug blocker")
        else:
            binding = [symbol for dll in ctx["load_imports"] for symbol in dll["symbols"]
                       if symbol["iat_slot_rva"] == "0x253b0"]
            require(binding == [dict(iat_slot_rva="0x253b0", name="_stricmp", catalogued_service=False,
                                     catalogued_data_export=False)], "load inventory")
            focused = [line for line in events[0] if int(line.split()[1]) in (0x174dd, 0x17901)]
            require(focused == [f"walk {0x174dd} 2 256 candidate {0x253b0}",
                                f"deferred {0x174dd} 0x174dd: CALL64r [ffd0]: unsupported import "
                                "msvcrt.dll!_stricmp at IAT slot 0x253b0",
                                f"walk {0x17901} 1 256 unproved 0"], focused)
        visits = [int(line.split()[2]) for line in events[0] if line.startswith("walk ")]
        summary = dict(trace_sha256=sha256(probe.stdout.encode()).hexdigest(),
                       walks=len(visits), visited_total=sum(visits), largest_walk=max(visits),
                       deferred=sum(line.startswith("deferred ") for line in events[0]))
        if not debug:
            summary["focused"] = focused
        evidence[config] = dict(sha256=sha256((tree / "bin/qrencode.exe").read_bytes()).hexdigest(),
                                bases=list(map(hex, bases)), table_trace=traces[0], imports=summary,
                                counts={key: len(ctx[key]) for key in
                                        ("calls", "unresolved_calls", "execution_imports", "tail_transfers")})
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("usage: verify.py BASE_BIN CANDIDATE_BIN PRIVATE_IMAGES EVIDENCE")
    inspect(*map(Path, sys.argv[1:]))
