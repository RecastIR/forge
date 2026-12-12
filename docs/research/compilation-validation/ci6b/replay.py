"""Offline CI.6a trace comparison and progress cost. Never issues a producer receipt."""
import contextlib
import json
from pathlib import Path
import statistics
import sys
import tempfile
import time
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
ARCHIVE = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(HERE.parents[3] / "tests/integration"), str(ARCHIVE)]
from compare_split import compare
from profile_report import profile
import process_execution as owner
import process_inventory as policy


def replay(events, methods, reference, enabled):
    # Identical preloaded events, method summaries and stream destinations.
    # Isolate the incremental cost of the flushed progress records.
    with (tempfile.TemporaryFile(mode="w+") as progress, tempfile.TemporaryFile(mode="w+") as output,
          contextlib.redirect_stdout(output)):
        observer = owner.Observer(progress)
        if not enabled:
            observer.progress = lambda *args: None
        stack = []
        before = time.perf_counter_ns()
        for row in events:
            kind, name = row["kind"], row["method"]
            if kind == "start":
                observer.begin(name)
            elif kind == "batch":
                observer.progress("batch", len(observer.batches), row["fixture"], row["entry"], row["ids"])
                observer.batches.append(methods[name]["batches"][len(observer.batches)])
            elif kind == "batch-return":
                observer.progress("compared", len(observer.batches))
            elif kind == "enter":
                stack.append(row["params"])
                observer.subtests.append(stack[-1])
                observer.progress("enter", len(observer.subtests), stack[-1])
            elif kind == "leave":
                observer.progress("leave", stack.pop())
            elif kind == "launch":
                observer.attempts += 1
                command = methods[name]["calls"][len(observer.calls)]
                observer.progress("launch", observer.attempts, *command[:-1])
            elif kind == "exit":
                observer.calls.append(command)
                observer.progress("returned", observer.attempts, row["status"])
            elif kind == "return":
                if name == policy.MANAGED:
                    for category in ("cases", "mutations"):
                        for item in reference[category]:
                            observer.reference(category, item["id"])
                if name in (policy.MANAGED, policy.RETIREMENT):
                    observer.progress("published", "memory-events.json", "0" * 64)
                observer.complete(name)
                observer.progress("end", name, len(observer.completed))
        elapsed = (time.perf_counter_ns() - before) / 1e6
        assert not stack
        return observer.completed, observer.sequence, progress.tell(), output.tell(), elapsed


def measure(preset, trial, group, reference):
    path = trial / group / "progress.jsonl"
    methods, _ = profile(path)
    events = [json.loads(line) for line in path.read_text().splitlines()]
    expected = policy.inventory()[group]
    times = {True: [], False: []}
    for iteration in range(10):
        for enabled in ((True, False) if iteration % 2 == 0 else (False, True)):
            result, count, size, total, ms = replay(events, methods, reference, enabled)
            assert list(result.items()) == list(expected.items())
            times[enabled].append(ms)
            if enabled:
                stream = total
    case = ElementTree.parse(trial / "junit.xml").find(f".//testcase[@name='local_{group}']")
    assert case.get("status") == "run" and case.find("failure") is None
    # Allow 4 KiB for selection, completion and framing on top of original output.
    projected = len(case.findtext("system-out").encode()) + stream + 4096
    assert projected < 1048576 and size < owner.LIMIT
    return dict(preset=preset, group=group, archived_ctest_seconds=float(case.get("time")),
                inventory_sha256=policy.digest(expected), progress_records=count, progress_bytes=size,
                projected_bytes=projected, median_enabled_ms=statistics.median(times[True]),
                median_disabled_ms=statistics.median(times[False]), enabled_ms=times[True], disabled_ms=times[False])


original = json.loads((HERE.parent / "ci6/inventory.json").read_bytes())["methods"]
report = []
for preset in ("dev", "sanitize"):
    trial = ARCHIVE / "local" / (preset + "-split")
    compare(trial, original)
    reference = json.loads((trial / "memory-events.json").read_bytes())["reference"]
    assert len(reference["cases"]) == 31 and len(reference["mutations"]) == 5
    rows = [measure(preset, trial, group, reference) for group in ("process", "managed")]
    policy.check_budget({row["group"]: row["archived_ctest_seconds"] for row in rows})
    report.extend(rows)
print(json.dumps(report, indent=2))
