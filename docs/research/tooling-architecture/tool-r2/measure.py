"""Rotate warm operations, real CLI calls and paired compiler caches separately."""

import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import tracemalloc
from xml.etree import ElementTree as ET

from lab import ROOT, HERE, R1, C, GO, reports, stage, bench, current, python, save
from stage import stage as original
from inprocess import evaluate, native
from reference_facts import elementtree_facts


def sample(path, preset, task, bad):
    data = path.read_bytes()
    dest = io.StringIO()
    required = native.RELEASE_REQUIRED if preset == "release" else native.REQUIRED

    def op():
        try:
            tree = ET.fromstring(data)
        except ET.ParseError:
            if not bad:
                raise
            return
        if bad:
            raise ValueError("accepted malformed document")
        rows = tree.findall(".//testcase")
        if task == "admit":
            return evaluate(rows, preset, path, dest)
        if task == "generic":
            current.same(native.missing_oracles(rows, required, historical=True), [])
            for channel in ("system-out", "system-err"):
                native.oracle_streams(rows, channel)
            return
        result = elementtree_facts(tree)
        for c, row in zip(rows, result["cases"], strict=True):
            for channel in ("system-out", "system-err"):
                row[channel] = [s.text or "" for s in c.findall(channel)]
        return result

    with contextlib.redirect_stderr(dest):
        op()
        cpu = time.process_time_ns()
        start = time.perf_counter_ns()
        n = 0
        while time.perf_counter_ns() - start < 250_000_000:
            op()
            n += 1
        wall, used = time.perf_counter_ns() - start, time.process_time_ns() - cpu
        tracemalloc.start()
        retained = op()
        peak = tracemalloc.get_traced_memory()[1]
        blocks = len(tracemalloc.take_snapshot().traces)
        tracemalloc.stop()
        del retained
    return [n, wall, used, blocks, peak]


def rotate(items, count):
    for i in range(count):
        order = list(items)
        k = i % len(order)
        yield from order[k:] + order[:k]


def extract(work, variants, paths):
    for key, d in variants.items():
        text = (HERE / "testdata/sample_test.go").read_text()
        if key == "extended":
            text = text.replace('"github.com/RecastIR/forge/tools/internal/ctestreport"', "")
            text = text.replace("ctestreport.Parse(data)", "scanReport(data, true)")
        (d / "sample_test.go").write_text(text)
        subprocess.run(["go", "test", *GO, "-c", "-o", "sample", "."], cwd=d, check=True)
    samples = {}
    for label, path in paths.items():
        bad = label in ("early", "late")
        tasks = ["facts"]
        if label in ("dev", "sanitize", "release"):
            tasks.extend(["generic", "admit"])
        for task in tasks:
            for key in rotate(["python", *variants], 7):
                if key == "python":
                    values = sample(path, label, task, bad)
                else:
                    env = os.environ | {
                        "PRESET": label,
                        "REPORT": str(path),
                        "TASK": task,
                        "BAD": "1" if bad else "",
                    }
                    lines = subprocess.check_output(
                        [variants[key] / "sample", "-test.run=^TestSample$"], env=env
                    )
                    values = list(map(int, lines.splitlines()[0].split()))
                    current.same(len(values), 5)
                samples.setdefault(f"{label}/{task}/{key}", []).append(values)
            save("warm", samples)
            print(label, task, flush=True)


def cli(work, variants, prepared, paths):
    helper = work / "rss"
    subprocess.run(["go", "build", *GO, "-o", helper, R1 / "xml/rss.go"], cwd=ROOT / "tools", check=True)
    samples = {}
    for role in ("dev", "sanitize", "release", "reject", "early", "late"):
        preset = role if role in ("dev", "sanitize", "release") else "dev"
        case = "wrong_command" if role == "reject" else "original"
        row, path = next((r, p) for r, p in prepared if (r["preset"], r["case"]) == (preset, case))
        bad = role in ("early", "late")
        if bad:
            path = paths[role]
        commands = {"python": python(preset, path)}
        commands.update({k: [d / "gate", "admit", C, preset, path, "1"] for k, d in variants.items()})
        for key in rotate(commands, 50):
            expected = (1 if key == "python" else 4) if bad else row["python_exit"]
            result, (out, err) = bench.invoke(commands[key], C, expected=expected)
            current.same(out, b"")
            if not bad:
                current.same(err, row["python_stderr"].encode())
            elif not err:
                raise ValueError("missing diagnostic")
            samples.setdefault(role + "/" + key, []).append([result["ns"], result["user"], result["system"]])
        for key, argv in commands.items():
            expected = (1 if key == "python" else 4) if bad else row["python_exit"]
            samples[role + "/" + key + "/rss_KiB"] = [
                int(subprocess.check_output([helper, str(expected), *argv])) for _ in range(5)
            ]
        save("cli", samples)
        print("cli", role, flush=True)


def builds(work):
    old = work / "control"
    original(C, old, "original")
    dirs = {"extended": old, "r2": ROOT / "tools/ctest-junit"}
    results = {}
    for key in rotate(dirs, 5):
        with tempfile.TemporaryDirectory() as cache:
            previous = None
            for state in ("cold", "cached"):
                out = work / (key + "-" + state)
                with contextlib.chdir(dirs[key]):
                    os.environ["GOCACHE"] = cache
                    stats, _ = bench.invoke(["go", "build", *GO, "-o", out, "."], dirs[key])
                stats.update(size=out.stat().st_size, sha256=current.digest(out.read_bytes()))
                if previous:
                    current.same(previous, stats["sha256"])
                previous = stats["sha256"]
                results.setdefault(key + "/" + state, []).append(stats)
                save("builds", results)
        print("build", key, flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        if "builds" in sys.argv:
            builds(work)
        else:
            prepared, paths = reports(work)
            data = paths["dev"].read_bytes()
            for name, raw in (("early", b"<a></b>" + data), ("late", data + b"<")):
                paths[name] = work / (name + ".xml")
                paths[name].write_bytes(raw)
            save(
                "reports",
                {
                    k: dict(size=p.stat().st_size, sha256=current.digest(p.read_bytes()))
                    for k, p in paths.items()
                },
            )
            variants = stage(work)
            if "warm" in sys.argv:
                extract(work, variants, paths)
            if "cli" in sys.argv:
                cli(work, variants, prepared, paths)
