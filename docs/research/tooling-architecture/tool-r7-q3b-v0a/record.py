"""Expand V.0 descriptors and independent synthetic clocks before running Go."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baseline
import driver
from bindings import load, save


def record(bundle):
    driver.record(bundle)
    save(bundle/"amendment.json", baseline.pins())
    outside = load(bundle/"outside.json")
    for witness in outside:
        case, leg = witness["id"].split("/")
        if not case.startswith("T"):
            continue
        # A normal first listing uses ten charged callbacks and immediate EOF.
        offset = 100_000 if leg in ("selected", "xml", "diagnostic") else 0
        if offset:
            witness["start_ns"] = [t + offset for t in witness["start_ns"]]
            witness["retiring_ns"] += offset
        if leg in ("list", "full", "selected", "writer", "overflow", "denied"):
            entry = offset + 100_000
            until = witness["retiring_ns"] + witness["budget_ns"]
            witness["drain_ns"] = [entry, until, until if leg == "writer" else entry]
    save(bundle/"outside.json", outside)


if __name__ == "__main__":
    record(Path(sys.argv[1]))
