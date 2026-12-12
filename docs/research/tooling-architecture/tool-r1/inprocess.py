"""Exercise integrated policy functions on the same current reports in a warm parent."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import tracemalloc
from xml.etree import ElementTree as ET
from inputs import M, current, cases, results, run

sys.path.insert(0, str(M / "tools"))
import native_oracles as native


def evaluate(facts, preset, path, dest):
    required = native.RELEASE_REQUIRED if preset == "release" else native.REQUIRED
    current.same(native.missing_oracles(facts, required), [])
    native.oracle_streams(facts, "system-out")
    native.oracle_streams(facts, "system-err")
    tests = json.loads(path.with_name("inventory.json").read_bytes(), object_pairs_hook=native.process.unique)["tests"]
    commands = native.configured_commands(tests, preset)
    if (sorted(t.get("name", "") for t in facts) != sorted(t["name"] for t in tests)
            or any(t.get("status") != "run" or any(t.find(k) is not None for k in
                   ("failure", "skipped", "error")) for t in facts)):
        raise ValueError("incomplete configured CTest suite")
    times, receipts = native.process.results(facts, release=preset=="release", commands=commands, run=run, preset=preset)
    dest.seek(0)
    dest.truncate()
    native.summarize(facts, times, receipts)


def sample(row, path):
    raw = path.read_bytes()
    dest = io.StringIO()
    preset = row["preset"]

    def parse():
        return ET.fromstring(raw).findall(".//testcase")

    facts = parse()
    records = {}
    operations = dict(parse=parse, policy=lambda: evaluate(facts, preset, path, dest),
                      complete=lambda: evaluate(parse(), preset, path, dest),
                      serialize=lambda: json.dumps(projection, separators=(",", ":")),
                      projection=lambda: native.junit_evidence(path))
    projection = native.junit_evidence(path)
    with contextlib.redirect_stderr(dest):
        for name, op in operations.items():
            op()
            samples = []
            for _ in range(5):
                cpu = time.process_time_ns()
                start = time.monotonic_ns()
                for _ in range(30):
                    op()
                samples.append([30, time.monotonic_ns()-start, time.process_time_ns()-cpu])
            tracemalloc.start()
            retained = op()
            peak = tracemalloc.get_traced_memory()[1]
            blocks = len(tracemalloc.take_snapshot().traces)
            tracemalloc.stop()
            records[name] = dict(samples=samples, peak_traced=peak, retained_blocks=blocks)
            if name in ("policy", "complete"):
                current.same(dest.getvalue(), row["python_stderr"])
    return records


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        rows = {r["preset"]: sample(r, p) for r, p in cases(Path(temp)) if r["case"] == "original"}
        (results / "inprocess.json").write_text(json.dumps(rows, indent=1)+"\n")
