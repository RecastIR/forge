"""Synthetic comparison only. Supply no application path."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

from events import calls, require, rows, settled

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tests/integration"))
import test_local_call as fixture
from pe_layout import Layout


def observe(program, image, base, status=0):
    result = subprocess.run([program, image, hex(base)], cwd=image.parent, capture_output=True,
                            stdin=subprocess.DEVNULL, timeout=30)
    require(result.returncode == status, (program.name, result.stderr[:120]))
    if status:
        require(result.stderr.startswith(b"LIFT_UNSUPPORTED_CONTROL_FLOW ") and
                len(result.stderr.splitlines()) == 1, "baseline diagnostic")
    else:
        require(not result.stderr, "observer diagnostic")
    return result.stdout


def check_completed(report, events, caller, sites, slot, names, delayed):
    imports = [line.split() for line in report.splitlines() if line.startswith(b"resolved ")]
    saved = [(int(row[2]), int(row[3]), int(row[4]), row[5], row[6]) for row in imports
             if int(row[3]) in sites]
    require(saved == [(caller, pc, slot, b"msvcrt.dll", b"_stricmp") for pc in sites],
            "incomplete synthetic publication")
    stages = [(tag, row[1]) for tag, row in events if row[0] == caller and tag in
              ("table", "begin", "recheck", "guards", "partition")]
    tables = [names[key + "_jump"] for key in ("option", "byte", "memory")]
    require([pc for tag, pc in stages if tag == "table"] == tables, "synthetic switches")
    first = stages.index(("begin", sites[0]))
    require(sum(tag == "table" for tag, _ in stages[:first]) == (3 if delayed else 1),
            "missing discovery order variation")
    require(stages[-2][0] == "guards" and stages[-2][1] == 3 and stages[-1][0] == "partition"
            and stages.index(("table", tables[-1])) < next(
                i for i, (tag, _) in enumerate(stages) if tag == "recheck"),
            "revalidation before final table or after partition")


def check(case, delayed):
    data = case.saved_image(reverse=delayed)
    names, _ = case.saved_probe(data)
    pe = case.folder / "input.exe"
    root = Path(os.environ["O"])
    sites = [names[f"invoke{i}"] for i in range(13)]
    slot = Layout(data).imported_slots()["msvcrt.dll", "_stricmp"]
    caller = names["sample"]
    reference = None
    for mode in ("ordinary", "instrumented"):
        for base in (0x140000000, 0x143210000):
            old = observe(root / f"base-{mode}/out/report", pe, base, 1)
            failure, = (line.split() for line in old.splitlines() if line.startswith(b"failure "))
            expected = names["byte_jump"] if delayed else sites[0]
            require(int(failure[2]) == caller and int(failure[4]) == expected and not any(
                line.startswith(b"resolved ") and int(line.split()[3]) in sites for line in old.splitlines()),
                "baseline unexpectedly published")
            path = root / f"head-{mode}/out"
            report = observe(path / "report", pe, base)
            ordered = []
            for tool in ("trace", "reverse"):
                count, events = settled(observe(path / tool, pe, base), report)
                frames = calls(events, caller, sites, slot, reverse=tool == "reverse")
                check_completed(report, events, caller, sites, slot, names, delayed)
                ordered.append(sorted(frames[13:]))
            require(ordered[0] == ordered[1], "fresh frame mismatch")
            key = old, report, ordered
            require(reference is None or key == reference, "profile or base disagreement")
            reference = key
    print("delayed", delayed, sha256(data).hexdigest(), "baseline", hex(int(failure[4])),
          "passes", count, "final frames", sorted(set(row[2:4] for row in ordered[0])),
          "13 fresh queries agree in both orders, bases and profiles")


def limits(case):
    for branches, padding, reason in [(0, 248, "state"), (123, 2, "predecessor")]:
        code = "\nje 1f\n1:" * branches + "\nnop" * padding
        data = case.saved_image([("setup0:", "setup0:" + code)], count=1)
        names, _ = case.saved_probe(data, failure=reason + " budget")
        for mode in ("ordinary", "instrumented"):
            path = Path(os.environ["O"], f"head-{mode}", "out")
            pe = case.folder / "input.exe"
            report, log = (observe(path / tool, pe, 0x140000000, 1) for tool in ("report", "trace"))
            _, events = settled(log, report)
            (pc, _, states, edges), = rows(events, "refusal")
            require(pc == names["invoke0"] and states <= 256 and edges == 256 and
                    (reason != "state" or states == 256), "over-budget refusal")
        print(reason, "refused at", states, "states", edges, "edges")


if __name__ == "__main__":
    fixture.MC, fixture.LINK, fixture.DLLTOOL = [
        Path(os.environ["L"], tool) for tool in ("llvm-mc", "lld-link", "llvm-dlltool")]
    fixture.CONTRACT = Path(os.environ["T"], "san/out/contract")
    fixture.LocalCall.setUpClass()
    try:
        for delayed in (False, True):
            check(fixture.LocalCall(), delayed)
        limits(fixture.LocalCall())
    finally:
        fixture.LocalCall.doClassCleanups()
