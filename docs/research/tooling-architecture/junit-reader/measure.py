"""Measure like-for-like report operations on the retained input bytes."""

import argparse
import gc
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import timeit
from xml.etree import ElementTree

from reference_facts import elementtree_facts, serialize
from validate import CORPUS, HERE, REPLAY, assert_equal, compare_all, cpu2_reports, read_json

ROOT = REPLAY.CHECKOUT
TOOLS = ROOT / "tools"
GO_ENV = dict(os.environ, GOTOOLCHAIN="local", GOWORK="off", GOENV="off", GOPROXY="off", GOSUMDB="off", GOFLAGS="")
HISTORICAL_INPUTS = ("ci5_dev", "pre_ci5_dev", "release", "a1_dev", "a1_sanitize", "a1_release")
BUILD_REPEATS = 5
PROCESS_REPEATS = 20
PHASE_REPEATS = 5
REPLAY_REPEATS = 3
MEMORY_REPEATS = 3


def call(args, *, env=None, cwd=None):
    return subprocess.run(args, env=env, cwd=cwd, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, check=True, timeout=180)


def timed(command):
    start = time.perf_counter_ns()
    command()
    return time.perf_counter_ns() - start


def process_compare(go, python):
    results = {"go": [], "python": []}
    commands = (("go", go), ("python", python))
    for index in range(PROCESS_REPEATS):
        for name, args in commands[::1 if index % 2 == 0 else -1]:
            results[name].append(timed(lambda: call(args)))
    return results


def resident_memory(command):
    mac = platform.system() == "Darwin"
    args = ["/usr/bin/time", "-l" if mac else "-v", *command]
    pattern = r"(\d+)\s+maximum resident set size" if mac else r"Maximum resident set size \(kbytes\):\s+(\d+)"
    values = []
    for _ in range(MEMORY_REPEATS):
        text = call(args).stderr.decode()
        value = re.search(pattern, text)
        if not value:
            raise ValueError(f"peak RSS not reported by {args[:2]}: {text}")
        values.append(int(value[1]) * (1 if mac else 1024))
    return values


def build_trial(binary, work):
    cold, warm = [], []
    for index in range(BUILD_REPEATS):
        cache = work / f"cold-{index}"
        cache.mkdir()
        env = dict(GO_ENV, GOCACHE=str(cache))
        args = ["go", "build", "-mod=readonly", "-o", binary, "./ctest-junit"]
        cold.append(timed(lambda: call(args, env=env, cwd=TOOLS)))
        warm.append(timed(lambda: call(args, env=env, cwd=TOOLS)))
        if index + 1 < BUILD_REPEATS:
            shutil.rmtree(cache)
    return {"cold_ns": cold, "warm_ns": warm, "bytes": binary.stat().st_size}, env


def reports(work):
    from unittest.mock import patch

    with patch.object(REPLAY, "ROOT", work / "authority"):
        REPLAY.materialize_frozen_sources(REPLAY.ROOT)
        REPLAY.verify_sources()
        for name in HISTORICAL_INPUTS:
            spec = REPLAY.MANIFEST["inputs"][name]
            archive = REPLAY.MANIFEST["archives"][spec["archive"]]
            yield {"id": name, **spec, "archive_sha256": archive["sha256"],
                   "member_sha256": archive["members"][spec["member"]]}, REPLAY.source_bytes(spec)
    yield from cpu2_reports()


def go_phases(path, env):
    result = call(["go", "test", "-mod=readonly", "-run", "^$", "-bench", "^BenchmarkReport/",
                   "-benchmem", "-benchtime=100ms", "-count", str(PHASE_REPEATS), "./ctest-junit"],
                  cwd=TOOLS, env=dict(env, FORGE_JUNIT_BENCH_REPORT=str(path)))
    phases = {"parse": [], "project": [], "serialize": []}
    for line in result.stdout.decode().splitlines():
        match = re.fullmatch(r"BenchmarkReport/(\w+)-\d+\s+\d+\s+(\S+) ns/op"
                             r"(?:\s+\S+ MB/s)?\s+(\d+) B/op\s+(\d+) allocs/op", line)
        if match:
            phase, ns, allocated, allocations = match.groups()
            phases[phase.lower()].append({"ns": float(ns), "allocated_bytes": int(allocated),
                                           "allocations": int(allocations)})
    assert_equal({key: len(values) for key, values in phases.items()}, dict.fromkeys(phases, PHASE_REPEATS))
    return phases


def python_phases(data):
    facts = elementtree_facts(ElementTree.fromstring(data))
    operations = {
        "parse": lambda: ElementTree.fromstring(data),
        "project": lambda: elementtree_facts(ElementTree.fromstring(data)),
        "serialize": lambda: serialize(facts),
    }
    iterations = 30
    return {phase: [round(seconds * 1e9 / iterations) for seconds in
                    timeit.Timer(operation, setup=gc.enable).repeat(repeat=PHASE_REPEATS, number=iterations)]
            for phase, operation in operations.items()}


def measure(binary, work):
    version = call(["go", "version"], env=GO_ENV, cwd=TOOLS).stdout.decode().strip()
    if version.split()[2] != "go1.27.4" or sys.version_info[:2] != (3, 12):
        raise ValueError("expected local go1.27.4 and Python 3.12")
    reference = [sys.executable, "-B", HERE / "reference_facts.py"]
    history = [sys.executable, "-B", CORPUS / "replay.py", "--check-raw", "--self-test"]

    build, env = build_trial(binary, work)
    startup = process_compare([binary, "--help"], [*reference, "--help"])
    rows = []
    for identity, data in reports(work):
        path = work / (identity["id"] + ".xml")
        path.write_bytes(data)
        go, python = [binary, "--", path], [*reference, path]
        assert_equal(read_json(call(go).stdout), read_json(call(python).stdout))
        row = {**identity, "bytes": len(data), "process_ns": process_compare(go, python),
               "peak_rss_bytes": {"go": resident_memory(go), "python": resident_memory(python)},
               "go_in_process": go_phases(path, env), "python_in_process_ns": python_phases(data)}
        rows.append(row)
        print(f"Measured {identity['id']}", flush=True)

    # Keep archive verification, fixture setup, policy, and subprocess overhead
    # in the combined measurement. Time the mandatory prior replay separately.
    replay = [timed(lambda: call(history)) for _ in range(REPLAY_REPEATS)]
    combined = [timed(lambda: compare_all(binary)) for _ in range(REPLAY_REPEATS)]
    return {"host": {"system": platform.system(), "arch": platform.machine(), "version": platform.release(),
                     "macos": platform.mac_ver()[0], "logical_cpus": os.cpu_count(),
                     "go": version, "python": platform.python_version()},
            "build": build, "help_invocation_ns": startup, "report_operations": rows,
            "frozen_replay_ns": replay, "combined_validation_ns": combined}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, required=True)
    args = parser.parse_args()

    tools_build = ROOT / "build/tools"
    bin_dir = tools_build / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="junit-measure-", dir=tools_build) as work:
        binary = Path(work) / "ctest-junit"
        results = measure(binary, Path(work))
        binary.replace(bin_dir / binary.name)
    args.record.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
