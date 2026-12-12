"""Compare table reads to the linked PE and independent GNU instruction boundaries."""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

sys.path.insert(0, "tests/integration")
from pe_layout import Layout


def require(condition, message):
    if not condition:
        raise ValueError(message)


def independent(tree, config):
    data = (tree / "bin/qrencode.exe").read_bytes()
    manifest = json.loads(Path("tests/differential/workloads/qrencode/images.json").read_text())
    require(manifest[config] == dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest()),
            "input differs from the frozen PE")
    layout = Layout(data)
    base, = struct.unpack_from("<Q", data, layout.opt + 24)
    starts = set()
    for line in (tree / "gnu-asm.txt").read_text().splitlines():
        match = re.match(r"^\s*([0-9a-f]+):\t([0-9a-f ]+)\t", line)
        if match:
            rva = int(match[1], 16) - base
            pos = layout.file_offset(rva)
            raw = bytes.fromhex(match[2])
            require(data[pos:pos+len(raw)] == raw, "GNU disassembly input differs")
            starts.add(rva)

    # Independently reviewed instruction locations in the two hash-bound inputs.
    if config == "Debug":
        function, jump, compare, guard, load = 0x3b7e, 0x3beb, 0x3bc0, 0x3bc4, 0x3bdc
        addresses = (0x3bd5, 0x3be1)
    else:
        function, jump, compare, guard, load = 0x17400, 0x17478, 0x17466, 0x17469, 0x17471
        addresses = (0x17424,)
    require({function, jump, compare, guard, load, *addresses} <= starts, "missing dispatch step")
    require(data[layout.file_offset(guard):][:2] == b"\x0f\x87", "expected unsigned JA")
    count = 1 + data[layout.file_offset(guard)-1]
    table, = {rva + 7 + struct.unpack_from("<i", data, layout.file_offset(rva)+3)[0]
              for rva in addresses}
    targets = [table + struct.unpack_from("<i", data, layout.file_offset(table+4*i))[0]
               for i in range(count)]
    directory, size = layout.directory(3)
    pos = layout.file_offset(directory)
    end, = [limit for begin, limit, _ in struct.iter_unpack("<III", data[pos:pos+size])
            if begin == function]
    require(all(function <= target < end for target in targets), "outside the unwind range")
    flags = layout.u32(layout.section_header(table) + 36)
    stop = table + count * 4
    require(flags & 0xe0000000 == 0x40000000 and
            layout.file_offset(stop-1) == layout.file_offset(table) + count * 4 - 1 and
            layout.section_header(stop-1) == layout.section_header(table),
            "expected one readable, non-writable, non-executable file span")
    require(not any(site < stop and site + 8 > table for site in layout.dir64_fields()),
            "DIR64 touches the table")
    require(count == 119 and len(set(targets)) == 20 and set(targets) <= starts,
            "independent destinations or boundaries differ")
    return base, [function, jump, compare, guard, load, table], end, targets


def verify(trace, images, folder, config):
    tree = images / (config + "-1")
    base, header, end, expected = independent(tree, config)
    failure = json.loads((folder / f"{config}.jsonl").read_text().splitlines()[0])
    results = []
    for address in (base, base + 0x3210000):
        proc = subprocess.run([trace, tree / "bin/qrencode.exe", hex(address)],
                              capture_output=True, text=True, timeout=30)
        require(proc.returncode == 1 and proc.stderr.strip() ==
                failure["code"] + " " + failure["message"], "trace changed the admission failure")
        events = proc.stdout.splitlines()
        rows = [list(map(int, line.split()[1:])) for line in events if line.startswith("table ")]
        matches = [row for row in rows if row[1] == header[1]]
        require(matches and all(row == header + expected for row in matches), "dispatch differs")
        results.append(events)
    require(results[0] == results[1], "recovery trace changed at the alternative guest base")
    record = dict(guest_bases=[hex(base), hex(base + 0x3210000)],
                  function_end_exclusive=hex(end),
                  **dict(zip(("function", "jump", "compare", "guard", "load", "table"), map(hex, header))),
                  guard_validation_observed=f"validated {header[0]}" in results[0],
                  ordered=list(map(hex, expected)), distinct=list(map(hex, sorted(set(expected)))))
    (folder / f"{config}-table.json").write_text(json.dumps(record, indent=2) + "\n")
    print(config, len(expected), len(set(expected)), "guard validation observed",
          record["guard_validation_observed"])


if __name__ == "__main__":
    if len(sys.argv) < 5 or not set(sys.argv[4:]) <= {"Debug", "Release"}:
        sys.exit("usage: verify.py TRACE IMAGES EVIDENCE Debug [Release]")
    executable, root, destination = map(Path, sys.argv[1:4])
    for name in sys.argv[4:]:
        verify(executable, root, destination, name)
