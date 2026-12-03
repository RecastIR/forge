#!/usr/bin/env python3
"""Collect CI.1b evidence from already-built Apple Silicon presets."""

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
OFFLINE = ["/usr/bin/sandbox-exec", "-p", '(version 1)(allow default)(deny network-outbound (remote ip "*:*"))']
ORDERS = {1: (1, 2, 3, 4), 2: (3, 4, 1, 2), 3: (4, 2, 1, 3)}
SANITIZER = re.compile(r"AddressSanitizer|UndefinedBehaviorSanitizer|LeakSanitizer|runtime error:", re.IGNORECASE)


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def capture(command, **kwargs):
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, errors="replace", **kwargs)
    return {"exit": result.returncode, "stdout": result.stdout, "stderr": result.stderr}


def checked_output(command):
    return subprocess.check_output(command, cwd=ROOT, text=True).strip()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build_identity(build):
    candidates = [build / "forge", *sorted(build.glob("*.a"))]
    candidates.extend(path for path in sorted((build / "tests").iterdir())
                      if path.is_file() and os.access(path, os.X_OK))
    return {str(path.relative_to(build)): digest(path) for path in candidates}


def ctest_command(build):
    return ["ctest", "--test-dir", str(build), "-C", "Debug", "--no-tests=error"]


def setup(build, evidence):
    inventory = json.loads(checked_output(ctest_command(build) + ["--show-only=json-v1"]))
    if not inventory.get("tests"):
        raise ValueError("The configured CTest inventory is empty")
    write_json(evidence / "inventory.json", inventory)
    write_json(evidence / "build-identity.json", build_identity(build))
    write_json(evidence / "environment.json", {
        "revision": checked_output(["git", "rev-parse", "HEAD"]),
        "tested_tree_parent": checked_output(["git", "rev-parse", "HEAD^1"]),
        "machine": platform.machine(),
        "model": checked_output(["sysctl", "-n", "hw.model"]),
        "cpu_count": os.cpu_count(),
        "memory_bytes": int(checked_output(["sysctl", "-n", "hw.memsize"])),
        "runner_image": os.environ.get("ImageOS"),
        "runner_image_version": os.environ.get("ImageVersion"),
        "run_id": os.environ.get("FORGE_TEST_RUN_ID"),
        "conan_lock_sha256": digest(ROOT / "conan.lock"),
        "selected_environment": {name: os.environ.get(name) for name in (
            "CMAKE_BUILD_PARALLEL_LEVEL", "FORGE_TEST_PROVISIONING", "LLVM_DIR", "LLVM_CONFIG",
            "ASAN_OPTIONS", "UBSAN_OPTIONS", "LSAN_OPTIONS",
        )},
    })
    shutil.copyfile(build / "CMakeCache.txt", evidence / "CMakeCache.txt")


def memory_snapshot():
    return {"vm_stat": capture(["/usr/bin/vm_stat"], timeout=4),
            "swap_usage": capture(["/usr/sbin/sysctl", "-n", "vm.swapusage"], timeout=4)}


def process_table():
    result = subprocess.run(["/bin/ps", "-ww", "-axo", "pid=,ppid=,pgid=,rss=,state=,lstart=,comm="],
                            text=True, capture_output=True, check=True, timeout=4)
    processes = {}
    for line in result.stdout.splitlines():
        pid, parent, group, rss, state, day, month, date, clock, year, command = line.split(maxsplit=10)
        processes[int(pid)] = {
            "pid": int(pid), "parent": int(parent), "group": int(group), "rss_kib": int(rss),
            "state": state, "started": " ".join((day, month, date, clock, year)), "command": command,
        }
    return processes


def process_family(root, known):
    processes = process_table()
    family = {pid for pid, process in processes.items()
              if process["group"] == root or known.get(pid) == process["started"]}
    while True:
        descendants = {pid for pid, process in processes.items() if process["parent"] in family}
        if descendants <= family:
            break
        family.update(descendants)
    observed = [processes[pid] for pid in sorted(family)]
    known.update((process["pid"], process["started"]) for process in observed)
    return observed


def sample_processes(root, started, known, done, measurements, path):
    peak = measurements["peak_rss"]
    next_memory_sample = 0
    with gzip.open(path, "wt", encoding="utf-8") as trace:
        while True:
            seconds = time.monotonic() - started
            try:
                processes = process_family(root, known)
                rss = sum(process["rss_kib"] for process in processes)
                sample = {"seconds": round(seconds, 3), "rss_kib": rss, "processes": processes}
                if rss > peak["rss_kib"]:
                    peak.update(sample)
                if seconds >= next_memory_sample:
                    sample["memory"] = memory_snapshot()
                    next_memory_sample = seconds + 10
                trace.write(json.dumps(sample, separators=(",", ":")) + "\n")
                measurements["process_samples"] += 1
            except (OSError, subprocess.SubprocessError, ValueError) as error:
                measurements["sample_errors"].append(str(error))
            if done.wait(0.25):
                return


def observe_cleanup(root, known):
    found = process_family(root, known)
    survivors = found
    until = time.monotonic() + 5
    while survivors and time.monotonic() < until:
        time.sleep(0.25)
        survivors = process_family(root, known)
    return {"at_exit": found, "after_settling": survivors}


def run_ctest(build, evidence, workers):
    result = evidence / "required-tests.xml"
    command = OFFLINE + ctest_command(build) + ["--parallel", str(workers), "--verbose", "--output-on-failure",
                                               "--output-junit", str(result)]
    measurements = {"command": command, "workers": workers, "process_samples": 0, "sample_errors": [],
                    "peak_rss": {"rss_kib": 0}, "memory_before": memory_snapshot()}
    known = {}
    done = threading.Event()
    env = os.environ | {"CTEST_PARALLEL_LEVEL": str(workers), "FORGE_TEST_PROVISIONING": "1"}
    with (evidence / "ctest.log").open("wb") as log:
        started = time.monotonic()
        subprocess_args = dict(cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        with subprocess.Popen(command, **subprocess_args) as process:
            worker = threading.Thread(target=sample_processes, args=(process.pid, started, known, done,
                                      measurements, evidence / "processes.jsonl.gz"))
            worker.start()
            try:
                measurements["ctest_exit"] = process.wait()
                measurements["seconds"] = round(time.monotonic() - started, 3)
            finally:
                done.set()
                worker.join()
            try:
                measurements["cleanup"] = observe_cleanup(process.pid, known)
            except (OSError, subprocess.SubprocessError, ValueError) as error:
                measurements["cleanup_error"] = str(error)
    measurements["memory_after"] = memory_snapshot()
    write_json(evidence / "resources.json", measurements)
    return measurements


def junit_evidence(path):
    if not path.is_file():
        return {"cases": [], "behavior": {}}
    cases = ElementTree.parse(path).findall(".//testcase")
    behavior_tests = ("codegen", "native", "differential")
    return {
        "cases": sorted([test.get("name"), test.get("status"), test.find("failure") is not None,
                         test.find("skipped") is not None, test.find("error") is not None] for test in cases),
        "behavior": {test.get("name"): test.findtext("system-out") for test in cases
                     if test.get("name") in behavior_tests},
    }


def gate_oracle_evidence(path):
    text = (ROOT / "tools/test-forge.sh").read_text(encoding="utf-8")
    marker = "stage \"${preset}_oracles\" python3 - \"$result\" <<'PYTHON'\n"
    if text.count(marker) != 1:
        raise ValueError("Expected the original native gate oracle checker")
    code, end, _ = text.split(marker, 1)[1].partition("\nPYTHON\n")
    if not end:
        raise ValueError("Missing end of native gate oracle checker")
    return capture([sys.executable, "-B", "-", str(path)], input=code)


def measure(build, evidence, round_id):
    for workers in ORDERS[round_id]:
        trial = evidence / f"round-{round_id}" / f"jobs-{workers}"
        trial.mkdir(parents=True)
        fixture_root = build / "fixtures" / "Debug"
        if fixture_root.is_dir():
            shutil.rmtree(fixture_root)
        for log in (build / "Testing" / "Temporary").glob("Last*.log"):
            log.unlink()
        measurements = run_ctest(build, trial, workers)
        for log in (build / "Testing" / "Temporary").glob("Last*.log"):
            shutil.copyfile(log, trial / log.name)
        log_lines = (trial / "ctest.log").read_text(encoding="utf-8", errors="replace").splitlines()
        findings = [line for line in log_lines if SANITIZER.search(line)]
        (trial / "sanitizer.log").write_text("\n".join(findings) + ("\n" if findings else ""), encoding="utf-8")
        artifacts = {str(path.relative_to(fixture_root)): digest(path)
                     for path in sorted(fixture_root.rglob("*")) if path.is_file()}
        write_json(trial / "fixtures.json", artifacts)
        write_json(trial / "build-identity.json", build_identity(build))
        observation = junit_evidence(trial / "required-tests.xml")
        observation["required_oracles"] = gate_oracle_evidence(trial / "required-tests.xml")
        observation["metadata"] = capture(OFFLINE + [str(build / "forge"), "inspect",
                                                      str(fixture_root / "metadata.exe"), "--strict"], timeout=30)
        write_json(trial / "behavior.json", observation)
        print(f"{build.name} round {round_id} at {workers}: {measurements['seconds']}s, "
              f"CTest exit {measurements['ctest_exit']}, "
              f"sampled peak RSS {measurements['peak_rss']['rss_kib'] / 1024:.1f} MiB", flush=True)
        cleanup = measurements.get("cleanup")
        if cleanup is None or cleanup["after_settling"]:
            raise RuntimeError(f"CTest process cleanup needs investigation. See {trial / 'resources.json'}")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def compare(evidence):
    expected_inventory = sorted(test["name"] for test in read_json(evidence / "inventory.json")["tests"])
    expected_binaries = read_json(evidence / "build-identity.json")
    baseline = evidence / "round-1" / "jobs-1"
    expected_behavior = read_json(baseline / "behavior.json")
    expected_fixtures = read_json(baseline / "fixtures.json")
    rows = []
    for round_id, order in ORDERS.items():
        for workers in order:
            trial = evidence / f"round-{round_id}" / f"jobs-{workers}"
            behaviors = read_json(trial / "behavior.json")
            resources = read_json(trial / "resources.json")
            fixtures = read_json(trial / "fixtures.json")
            cases = behaviors["cases"]
            cleanup = resources.get("cleanup", {})
            checks = {
                "inventory": sorted(case[0] for case in cases) == expected_inventory,
                "outcomes": resources["ctest_exit"] == 0 and cases == expected_behavior["cases"],
                "oracles": behaviors["required_oracles"]["exit"] == 0,
                "deterministic_behavior": behaviors["metadata"]["exit"] == 0 and behaviors == expected_behavior
                                          and len(behaviors["behavior"]) == 3 and all(behaviors["behavior"].values()),
                "fixtures": bool(fixtures) and fixtures == expected_fixtures,
                "binaries": read_json(trial / "build-identity.json") == expected_binaries,
                "sanitizer_diagnostics": (trial / "sanitizer.log").stat().st_size == 0,
                "process_cleanup": cleanup.get("after_settling") == [],
                "resource_samples": resources["peak_rss"]["rss_kib"] > 0 and not resources["sample_errors"],
            }
            rows.append({"round": round_id, "workers": workers, "seconds": resources["seconds"],
                         "peak_rss_kib": resources["peak_rss"]["rss_kib"], "checks": checks,
                         "ctest_exit": resources["ctest_exit"],
                         "pass": sum(case[1] == "run" and not any(case[2:]) for case in cases),
                         "skip": sum(case[3] for case in cases), "cases": len(cases)})
    levels = []
    serial = {row["round"]: row["seconds"] for row in rows if row["workers"] == 1}
    for workers in range(1, 5):
        group = [row for row in rows if row["workers"] == workers]
        levels.append({"workers": workers, "median_seconds": statistics.median(row["seconds"] for row in group),
                       "all_checks": all(all(row["checks"].values()) for row in group),
                       "beats_serial_each_round": all(row["seconds"] < serial[row["round"]] for row in group)})
    write_json(evidence / "comparison.json", {"runs": rows, "levels": levels})
    if not levels[0]["all_checks"]:
        raise ValueError("Serial baseline failed at least one evidence check")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("preset", choices=("dev", "sanitize"))
    parser.add_argument("action", choices=("setup", "1", "2", "3", "compare"))
    args = parser.parse_args()
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        parser.error("Native qualification requires Darwin arm64")
    build = ROOT / "build" / args.preset
    evidence = ROOT / "build" / "ctest-qualification" / args.preset
    if args.action == "setup":
        setup(build, evidence)
    elif args.action == "compare":
        compare(evidence)
    else:
        measure(build, evidence, int(args.action))


if __name__ == "__main__":
    main()
