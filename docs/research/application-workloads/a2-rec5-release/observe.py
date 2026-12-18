"""One cleared, read-only Release observation. Only the host observer is executable."""
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / name) for name in ("a2-crt4", "a2-rec4-guard")]
from private_input import Layout, MANIFEST, ROOT, checked, require
from switches import BASES, SWITCHES, signed_entries


def compare_image(data, base, csv):
    layout = Layout(data)
    require(layout.imported_slots()["msvcrt.dll", "_stricmp"] == 0x253b0, "ordinary slot")
    require(layout.u32(layout.opt + 16) == 0x14d0 and
            struct.unpack_from("<Q", data, layout.opt + 24)[0] == BASES[0], "PE identity")
    with csv.open("rb") as stream:
        evidence = signed_entries(stream)
    for jump, spec in SWITCHES.items():
        raw = struct.unpack_from(f"<{spec.count}i", data, layout.file_offset(spec.table))
        actual = tuple((word, spec.table + word) for word in raw)
        require(actual == evidence[jump] and all(base + spec.table + word == base + target
                                                for word, target in actual), "ordered signed table")


def run(side, mode, tool, base):
    require(side in ("base", "head") and mode in ("ordinary", "instrumented") and
            tool in ("binding", "report", "trace") and base in BASES, "observer selection")
    root = Path(os.environ["O"]).resolve(strict=True)
    require(root.is_relative_to(ROOT / "build/tmp"), "expected private build scratch")
    job = root / f"{side}-{mode}"
    executable = job / "out" / tool
    hashes = dict(line.split()[::-1] for line in (job / "SHA256SUMS").read_text().splitlines())
    require(sha256(executable.read_bytes()).hexdigest() == hashes[f"out/{tool}"], "observer drift")
    folder = job / f"{base:x}-{tool}"
    folder.mkdir(mode=0o700)
    receipt = json.loads(Path(os.environ["RECEIPT"]).read_bytes())
    old = receipt["identity"]
    require(receipt["entry"] == 0x14d0 and receipt["base"] == BASES[0] and
            old["sha256"] == MANIFEST["Release"]["sha256"], "previous receipt")

    path, before, data = checked("Release")
    try:
        require(before[:4] == tuple(old[k] for k in ("device", "inode", "bytes", "mtime")),
                "identity differs from prior receipt")
        compare_image(data, base, root / "tables.csv")
        start = time.monotonic()
        child = subprocess.run([executable, path, hex(base)], cwd=folder, stdin=subprocess.DEVNULL,
                               capture_output=True, timeout=30, env=dict(os.environ, TMPDIR=str(job / "tmp")))
        elapsed = time.monotonic() - start
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)  # Exactly one child per process.
    finally:
        require(checked("Release")[1] == before, "Release identity changed during observation")
    require(child.returncode in (0, 1) and elapsed < 30, "failed observer or time limit")
    require((not child.stderr if child.returncode == 0 else
             len(child.stderr.splitlines()) == 1 and child.stderr.startswith(b"LIFT_")),
            "unexpected diagnostics or instrumentation failure")
    (folder / "stdout").write_bytes(child.stdout)
    (folder / "stderr").write_bytes(child.stderr)
    receipt = dict(wall=round(elapsed, 6), rss=usage.ru_maxrss, status=child.returncode,
                   user=usage.ru_utime, system=usage.ru_stime, identity=before,
                   digest=sha256(data).hexdigest(), base=base, side=side, mode=mode, tool=tool)
    (folder / "result.json").write_text(json.dumps(receipt, sort_keys=True) + "\n")
    print(side, mode, hex(base), tool, child.returncode, f"{elapsed:.4f}s", usage.ru_maxrss)


if __name__ == "__main__":
    run(*sys.argv[1:4], int(sys.argv[4], 0))
