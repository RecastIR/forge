"""Static observation only after separate Release clearance. No default input path."""
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import struct
import subprocess
import sys
import time

from evidence import Point, summarize

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a2-crt4"))
from private_input import Layout, MANIFEST, ROOT, checked, require
from compare import BASES, BYTE, MEMORY, OPTION, PIN, SLOT, START, SWITCHES, ledger

BASE = "554f38bb9b7cf0e53107b781e3d4ddbbb1dfb761"
SITE = Point(START, 0x1749c, 0x18170, 0x16cc0, 0x174a2)
GUARDS = {OPTION: (0x17469, 0x17471), BYTE: (0x175bb, 0x175cb), MEMORY: (0x178cf, 0x178e2)}


def expected(data, base):
    layout = Layout(data)
    require(layout.u32(layout.opt + 16) == 0x14d0 and
            struct.unpack_from("<Q", data, layout.opt + 24)[0] == BASES[0], "PE identity")
    require(layout.imported_slots()["msvcrt.dll", "_stricmp"] == SLOT, "wrong import slot")
    offset = layout.file_offset(SITE.pc)
    disp, = struct.unpack_from("<i", data, offset + 2)
    va, = struct.unpack_from("<Q", data, layout.file_offset(SITE.cell))
    require(data[offset:offset + 2] == b"\xff\x15" and SITE.next_pc == SITE.pc + 6 and
            base + SITE.next_pc + disp == base + SITE.cell and SITE.cell in layout.dir64_fields() and
            va - BASES[0] + base == base + SITE.target, "unexpected call or initializer")
    tables = []
    for jump, spec in SWITCHES.items():
        raw = struct.unpack_from(f"<{spec.count}i", data, layout.file_offset(spec.table))
        targets = tuple(spec.table + displacement for displacement in raw)
        require(len(set(targets)) == spec.distinct and
                all(0 <= target < layout.u32(layout.opt + 56) for target in targets), "table shape")
        tables.append((START, jump, spec.compare, *GUARDS[jump], spec.table, spec.default, *targets))
    return tables


def observe(job, tool, revision, base, previous):
    commit, tree = (job / "revision").read_text().split()
    require(commit == revision and tree == subprocess.check_output(
        ["git", "rev-parse", revision + "^{tree}"], text=True, cwd=ROOT, timeout=30).strip(), "revision")
    manifest = job / ("DISPATCH" if tool.startswith("on") else "SHA256SUMS")
    hashes = dict(row.split()[::-1] for row in manifest.read_text().splitlines())
    program = job / "out" / tool
    require(sha256(program.read_bytes()).hexdigest() == hashes["out/" + tool], "observer drift")
    folder = job / f"rec7-{base:x}-{tool}"
    folder.mkdir(mode=0o700)

    path, before, data = checked("Release")
    try:
        require(previous is None or before == previous, "image changed across observations")
        if "RECEIPT" in os.environ:
            receipt = json.loads(Path(os.environ["RECEIPT"]).read_bytes())
            old = receipt["identity"]
            require(old["sha256"] == PIN and receipt["entry"] == 0x14d0 and
                    receipt["base"] == BASES[0] and before[:4] == tuple(
                        old[k] for k in ("device", "inode", "bytes", "mtime")), "prior identity")
        tables = expected(data, base)
        start = time.monotonic()
        result = subprocess.run([program, path, hex(base)], cwd=folder, env=dict(os.environ, TMPDIR=str(job / "tmp")),
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        elapsed = time.monotonic() - start
    finally:
        require(checked("Release")[1] == before, "image changed during observation")

    require(elapsed < 30 and result.returncode in (0, 1) and
            (not result.stderr if result.returncode == 0 else
             len(result.stderr.splitlines()) == 1 and re.match(rb"[A-Z][A-Z0-9_]+ ", result.stderr)), "observer failure")
    (folder / "stdout").write_bytes(result.stdout)
    (folder / "stderr").write_bytes(result.stderr)
    record = dict(commit=commit, tree=tree, mode=job.name, base=hex(base), identity=before,
                  digest=PIN, tool=tool, wall=elapsed, status=result.returncode,
                  stdout=sha256(result.stdout).hexdigest(), stderr=sha256(result.stderr).hexdigest())
    (folder / "receipt.json").write_text(json.dumps(record, sort_keys=True) + "\n")
    return before, result.stdout, result.stderr, tables


def main():
    require(sys.argv[1:] == ["--cleared-release"] and os.environ.get("Q", "").startswith("/"),
            "requires separate clearance and an absolute root Q")
    require(MANIFEST["Release"] == {"bytes": 483138, "sha256": PIN}, "unexpected Release pin")
    candidate = os.environ["H"]
    require(candidate != BASE and len(candidate) == 40, "candidate revision")
    roots = [Path(os.environ[k], "checkpoint").resolve(strict=True) for k in ("B", "T")]
    require(roots[0] != roots[1] and all(r.is_relative_to(ROOT / "build/tmp") for r in roots),
            "separate private scratch roots")
    sites, identity = list(ledger()), None
    require(len(set(sites)) == 13, "saved inventory")
    for base in BASES:
        ordinary = {}
        for profile in ("ordinary", "instrumented"):
            baseline = None
            for variant, root, revision, pair in [
                ("157", roots[0], BASE, ("report", "trace")),
                ("off", roots[1], candidate, ("report", "trace")),
                ("on", roots[1], candidate, ("on", "on-trace")),
            ]:
                job = root / ("head-" + profile)
                identity, report, diagnostic, tables = observe(job, pair[0], revision, base, identity)
                identity, trace, error, repeat = observe(job, pair[1], revision, base, identity)
                require(error == diagnostic and tables == repeat, "observer disagreement")
                result = summarize(report, trace, SITE, sites, SLOT, tables)
                require(bool(error) == bool(result["refusal"]), "missing failure context")
                if error:
                    result["failure_code"] = error.split()[0].decode("ascii")
                    result["first_pc"] = hex(int(result["refusal"][3]))
                observation = report, trace, error
                if profile == "ordinary":
                    ordinary[variant] = observation
                else:
                    require(ordinary[variant] == observation, "profile disagreement")
                if variant == "157":
                    baseline = observation
                    result["historical_stop_reproduced"] = (
                        result.get("first_pc") == hex(SITE.pc) and
                        b"no complete validated IAT slot at 0x18170" in error)
                if variant == "off":
                    require(baseline == observation, "ordinary drift")
                result["saved"] = dict(zip(("bound", "revalidated", "published"), result["saved"], strict=True),
                                       total=len(sites))
                print(json.dumps(dict(result, base=hex(base), profile=profile, variant=variant,
                                      revision=revision, caller=hex(SITE.caller), call=hex(SITE.pc),
                                      cell=hex(SITE.cell), target=hex(SITE.target), resume=hex(SITE.next_pc),
                                      cell_va=hex(base + SITE.cell),
                                      initial_va=hex(base + SITE.target)), sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
