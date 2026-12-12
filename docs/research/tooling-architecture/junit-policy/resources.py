"""Measure the standalone gate and its component operations on authenticated reports."""

import argparse
import gc
import io
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import time
import timeit
from xml.etree import ElementTree

from compare import ROOT, assert_equal, reader, read_json
import measure as baseline

REPEATS = 5


def execute(argv):
    return subprocess.run(argv, capture_output=True, timeout=60, check=False)


def compare_commands(go, python, status):
    reference = execute(python)
    assert_equal(reference.returncode, status)
    expected = (reference.stdout, reference.stderr)
    samples = {k: [] for k in ("go", "python")}
    rss = {k: [] for k in samples}
    commands = (("go", go), ("python", python))
    for i in range(baseline.PROCESS_REPEATS):
        for key, cmd in commands[::1 if i % 2 == 0 else -1]:
            start = time.perf_counter_ns()
            result = execute(cmd)
            samples[key].append(time.perf_counter_ns() - start)
            if result.returncode != status or (result.stdout, result.stderr) != expected:
                raise ValueError(f"wrong {key} standalone result: {result.returncode}")
    mac = sys.platform == "darwin"
    for key, cmd in commands:
        for _ in range(baseline.MEMORY_REPEATS):
            result = execute(["/usr/bin/time", "-l" if mac else "-v", *cmd])
            assert_equal(result.returncode, status)
            pattern = rb"(\d+)\s+maximum resident set size" if mac else rb"Maximum resident set size \(kbytes\):\s+(\d+)"
            match = re.search(pattern, result.stderr)
            if match is None:
                raise ValueError(f"no peak RSS from {key}")
            rss[key].append(int(match[1]) * (1 if mac else 1024))
    return {"exit": status, "process_ns": samples, "peak_rss_bytes": rss}


def go_samples(path, suite, env):
    child = baseline.call(["go", "test", "-mod=readonly", "-run", "^$", "-bench", "^BenchmarkPolicy/",
                           "-benchmem", "-benchtime=100ms", "-count", str(REPEATS), "./ctest-junit"],
                          env=dict(env, FORGE_JUNIT_BENCH_REPORT=str(path), FORGE_JUNIT_SUITE=suite),
                          cwd=ROOT / "tools")
    phases = {}
    for line in child.stdout.decode().splitlines():
        match = re.fullmatch(r"BenchmarkPolicy/(\w+)-\d+\s+\d+\s+(\S+) ns/op\s+(\d+) B/op\s+(\d+) allocs/op", line)
        if match:
            name, ns, size, allocations = match.groups()
            phases.setdefault(name, []).append(dict(ns=float(ns), bytes=int(size), allocations=int(allocations)))
    return phases


def python_samples(data, suite, owner):
    def parse():
        return ElementTree.fromstring(data).findall(".//testcase")

    required = owner.REQUIRED if suite == "native" else owner.RELEASE_REQUIRED
    cases = parse()
    outputs = [(t.get("name"), t.findtext("system-out")) for t in cases if t.get("name") in owner.GROUPS]

    def gate(items):
        missing = owner.missing_oracles(items, required)
        owner.oracle_streams(items, "system-out")
        owner.oracle_streams(items, "system-err")
        return missing

    def lift():
        for group, text in outputs:
            owner.validate_output(group, text)

    phases = {
        "Facts": lambda: reader.elementtree_facts(ElementTree.fromstring(data)),
        "Policy": lambda: gate(cases),
        "Complete": lambda: gate(parse()),
        "Evidence": lambda: owner.junit_evidence(io.BytesIO(data)),
        "Filter": lambda: "^(" + "|".join(re.escape(name) for name in required) + ")$",
    }
    if outputs:
        phases["Lift"] = lift
    return {name: [round(x * 1e9 / 30) for x in timeit.Timer(op, setup=gc.enable).repeat(repeat=REPEATS, number=30)]
            for name, op in phases.items()}


def measure(work):
    version = baseline.call(["go", "version"], env=baseline.GO_ENV, cwd=ROOT / "tools").stdout.decode().strip()
    if version.split()[2] != "go1.27.4" or sys.version_info[:2] != (3, 12):
        raise ValueError("expected local go1.27.4 and Python 3.12")
    binary = work / "ctest-junit"
    build, env = baseline.build_trial(binary, work)
    result = {"host": dict(system=platform.system(), version=platform.release(), macos=platform.mac_ver()[0],
                           arch=platform.machine(), cpus=os.cpu_count(), go=version, python=platform.python_version()),
              "authority": reader.REPLAY.MANIFEST["baseline_commit"], "build": build, "filters": {}, "reports": []}
    with reader.frozen_sources(work / "frozen") as (owner, _):
        go = [binary, "--policy", "--root", ROOT]
        python = [sys.executable, "-B", owner.__file__]
        for suite in ("native", "release"):
            args = ["--suite", suite, "--ctest-regex"]
            result["filters"][suite] = compare_commands(go + args, python + args, 0)
        for identity, data in baseline.reports(work):
            name = identity["id"]
            suite = "release" if name.endswith("release") else "native"
            path = work / (name + ".xml")
            path.write_bytes(data)
            args = ["--suite", suite, "--", path]
            status = int(name == "pre_ci5_dev")
            process = compare_commands(go + args, python + args, status)
            projection = baseline.call([binary, "--evidence", "--root", ROOT, "--", path])
            assert_equal(read_json(projection.stdout), owner.junit_evidence(path))
            go_phases = go_samples(path, suite, env)
            py_phases = python_samples(data, suite, owner)
            assert_equal({k: len(v) for k, v in go_phases.items()}, dict.fromkeys(py_phases, REPEATS))
            result["reports"].append({**identity, "suite": suite, "bytes": len(data), **process,
                                      "go": go_phases, "python_ns": py_phases})
            print("Measured", name, flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, required=True)
    args = parser.parse_args()
    build = ROOT / "build/tools"
    build.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="policy-measure-", dir=build) as directory:
        result = measure(Path(directory))
    args.record.write_text(json.dumps(result, indent=2) + "\n")
