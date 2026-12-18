"""One cleared static observation. The only child is the native #157 observer."""

from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import struct
import subprocess
import sys
import time

from audit import BASES, CALL, PE, START, Image, chain, fingerprint, slice_counts

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a2-crt4"))
from private_input import Layout, MANIFEST, ROOT, checked, require


def raw_field(data):
    pe = Layout(data)
    require(pe.u32(pe.opt + 16) == 0x14d0 and
            struct.unpack_from("<Q", data, pe.opt + 24)[0] == BASES[0], "root or base")
    at = pe.file_offset(CALL)
    require(data[at:at+2] == b"\xff\x15", "expected RIP-relative memory CALL")
    disp, = struct.unpack_from("<i", data, at + 2)
    cell = CALL + 6 + disp
    require(cell == 0x18170 and pe.file_offset(cell) == 0x17770 and
            pe.file_offset(cell+7) == 0x17777, "operand or extent")
    initial, = struct.unpack_from("<Q", data, pe.file_offset(cell))
    require(initial == BASES[0] + 0x16cc0 and cell in pe.dir64_fields(), "initial field")
    require(pe.directory(12) == (0x252a0, 0x260) and pe.directory(13) == (0, 0) and
            pe.imported_slots()["msvcrt.dll", "__iob_func"] == 0x25350, "import layout")
    pdata, length = pe.directory(3)
    require(length >= 240 * 12 and pdata + 239 * 12 == 0x1eb34 and
            struct.unpack_from("<III", data, pe.file_offset(0x1eb34)) ==
            (0x16cc0, 0x16cdf, 0x1fb84), "runtime function")


def summarize(result, base):
    rows = result.decode("ascii").splitlines()
    require(rows[:5] == [
        f"caller 0x17400 block 0x17493 call 0x1749c next 0x174a2 base {base:#x}",
        "slot 0x18170 complete 0 overlap 0",
        f"cell .data file 0x17770 initial 0x140016cc0 selected {base + 0x16cc0:#x}",
        "candidate 0x16cc0 end 0x16cdf unwind 0x1fb84 size 8 indices 239",
        "partition 131 calls 3"], "unexpected observation")
    pred = {}
    for row in rows[5:]:
        kind, pc, *sources = row.split()
        dest = int(pc, 16)
        require(kind == "pred" and dest not in pred, "duplicate or malformed position")
        pred[dest] = tuple(int(p, 16) for p in sources)
    _, expected = Image("Release").graph(START)
    positions, counts = slice_counts(pred)
    require(positions == pred.keys() and chain(pred) == chain(expected), "tail or unreachable row")
    require(fingerprint(pred) == fingerprint(expected), ("public prefix differs", counts))
    print(*rows[:5], sep="\n")
    print(f"prefix positions/edges/unique={counts} sha256={fingerprint(pred)}")


def run(profile, base):
    require(profile in ("focus", "san") and base in BASES and __debug__, "profile or base")
    job = Path(os.environ["T"]).resolve(strict=True) / profile
    require(job.is_relative_to(ROOT / "build/tmp"), "private scratch")
    observer = job / "out/observe"
    digest = (job / "observer.sha256").read_text().split()[0]
    require(sha256(observer.read_bytes()).hexdigest() == digest, "observer changed")
    receipt = json.loads(Path(os.environ["RECEIPT"]).read_bytes())
    old = receipt["identity"]
    require(MANIFEST["Release"] == {"bytes": 483138, "sha256": PE} and
            old["sha256"] == PE and receipt["entry"] == 0x14d0 and receipt["base"] == BASES[0],
            "Release pin")
    path, before, data = checked("Release")
    try:
        require(before[:4] == tuple(old[k] for k in ("device", "inode", "bytes", "mtime")),
                "private receipt disagrees")
        raw_field(data)
        start = time.monotonic()
        child = subprocess.run([observer, path, hex(base)], stdin=subprocess.DEVNULL,
                               cwd=job / "tmp", env=dict(os.environ, TMPDIR=str(job / "tmp")),
                               capture_output=True, timeout=30)
        elapsed = time.monotonic() - start
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    finally:
        require(checked("Release")[1] == before, "changed input")
    require(child.returncode == 0 and not child.stderr and elapsed < 30, "observer failed")
    summarize(child.stdout, base)
    print(f"{profile} {base:#x} {elapsed:.6f} {usage.ru_maxrss} {sha256(child.stdout).hexdigest()}",
          file=sys.stderr)


if __name__ == "__main__":
    run(sys.argv[1], int(sys.argv[2], 0))
