"""Audit saved-dispatch rows in complete or interrupted local JUnits. Pass XML paths."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / "tests/integration"))
import saved_import


def inspect(path):
    tests = ElementTree.parse(path).findall(".//testcase")
    case, = [test for test in tests if test.get("name") == "native_executable"]
    stream = case.findtext("system-out") or ""
    if case.get("status") != "run" or any(case.find(s) is not None for s in ("failure", "skipped", "error")):
        raise ValueError(f"{path} lacks a complete native executable result")
    if "removed since it exceeds" in stream or stream.count("test_saved_import_dispatch (") != 1:
        raise ValueError(f"{path} lacks a complete method stream")

    expected = Counter()
    for mode in saved_import.POSITIVE:
        for base in saved_import.BASES:
            for suffix in ("ll", "o2.ll"):
                expected[f"saved-import {mode} {base:#x} baseline.{suffix} exit 42"] += 1
                if mode == "saved":
                    expected[f"saved-import saved {base:#x} mismatch.{suffix} exit 125"] += 1
    actual = Counter(line for line in stream.splitlines() if line.startswith("saved-import "))
    if actual != expected or len(actual) != 64:
        raise ValueError((path, expected - actual, actual - expected))

    incomplete = [t.get("name") for t in tests if t.get("status") != "run" or any(
        t.find(tag) is not None for tag in ("failure", "skipped", "error"))]
    return dict(junit_sha256=sha256(path.read_bytes()).hexdigest(), tests=len(tests), incomplete=incomplete,
                native_executable_seconds=float(case.get("time")), normal=60, guard_faults=4,
                rows_sha256=sha256("\n".join(sorted(actual.elements())).encode()).hexdigest())


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    print(json.dumps([inspect(Path(path)) for path in sys.argv[1:]], indent=2))
