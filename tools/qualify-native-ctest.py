#!/usr/bin/env python3
"""Build once and qualify CTest concurrency on Apple Silicon."""

import argparse
import gzip
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import statistics
import subprocess
import sys
import threading
import time
from xml.etree import ElementTree

from native_oracles import BEHAVIOR_TESTS, configured_commands, junit_evidence, process as process_policy


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cmake"))
from build_guard import reject_publication, reject_unowned

OFFLINE = ["/usr/bin/sandbox-exec", "-p", '(version 1)(allow default)(deny network-outbound (remote ip "*:*"))']
SANITIZER = re.compile(r"AddressSanitizer|UndefinedBehaviorSanitizer|LeakSanitizer|runtime error:", re.IGNORECASE)
TRIAL_TIMEOUT = 25 * 60
OBSERVATION_ERRORS = (OSError, subprocess.SubprocessError, ValueError)
MEASUREMENT_ERRORS = OBSERVATION_ERRORS + (RuntimeError,)


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def capture(command, **kwargs):
    try:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, errors="replace", **kwargs)
    except (OSError, subprocess.SubprocessError) as error:
        return {"exit": None, "stdout": "", "stderr": str(error)}
    return {"exit": result.returncode, "stdout": result.stdout, "stderr": result.stderr}


def checked_output(command):
    return subprocess.check_output(command, cwd=ROOT, text=True).strip()


def digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def manifest(root):
    return {str(path.relative_to(root)): digest(path) for path in sorted(root.rglob("*")) if path.is_file()}


def build_identity(build):
    candidates = [build / "forge", *sorted(build.glob("*.a"))]
    candidates.extend(path for path in sorted((build / "tests").iterdir())
                      if path.is_file() and os.access(path, os.X_OK))
    return {str(path.relative_to(build)): digest(path) for path in candidates}


def ctest_command(build):
    return ["ctest", "--test-dir", str(build), "-C", "Debug", "--no-tests=error"]


def setup(build, evidence, preset, schedule):
    reject_unowned(build)
    reject_unowned(evidence)
    evidence.mkdir(parents=True)
    setup_dir = evidence / "setup"
    setup_dir.mkdir()
    write_json(setup_dir / "plan.json", {"preset": preset, "build": str(build), "rounds": schedule})
    env = os.environ.copy()
    env["CMAKE_BUILD_PARALLEL_LEVEL"] = env.get("CMAKE_BUILD_PARALLEL_LEVEL") or "3"
    env["FORGE_CI_TIMING_FILE"] = str(setup_dir / "build-stages.tsv")
    (setup_dir / "build-stages.tsv").write_text("stage\tseconds\texit_code\n", encoding="utf-8")
    command = OFFLINE + ["make", "build", f"PRESET={preset}", "CONFIG=Debug", "BUILD_TESTING=ON",
                         f"BUILD_DIR={build}"]
    with (setup_dir / "build.log").open("wb") as log:
        subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    reject_unowned(build)
    inventory = json.loads(checked_output(ctest_command(build) + ["--show-only=json-v1"]))
    configured_commands(inventory["tests"], preset)
    names = [test["name"] for test in inventory["tests"]]
    if not names or len(set(names)) != len(names):
        raise ValueError("The configured CTest inventory is empty or contains duplicate names")
    write_json(setup_dir / "inventory.json", inventory)
    write_json(setup_dir / "build-identity.json", build_identity(build))
    toolchain = Path(os.environ["RUNNER_TEMP"]) / "forge-toolchain.txt" if os.environ.get("RUNNER_TEMP") else None
    if toolchain and toolchain.is_file():
        shutil.copyfile(toolchain, setup_dir / "toolchain.txt")
    write_json(setup_dir / "environment.json", {
        "revision": checked_output(["git", "rev-parse", "HEAD"]),
        "worktree_status": checked_output(["git", "status", "--porcelain"]),
        "machine": platform.machine(),
        "model": checked_output(["sysctl", "-n", "hw.model"]),
        "os": platform.platform(),
        "cpu_count": os.cpu_count(),
        "memory_bytes": int(checked_output(["sysctl", "-n", "hw.memsize"])),
        "runner_image": os.environ.get("ImageOS"),
        "runner_image_version": os.environ.get("ImageVersion"),
        "run_id": os.environ.get("FORGE_TEST_RUN_ID"),
        "conan_lock_sha256": digest(ROOT / "conan.lock"),
        "toolchain": {name: checked_output(command) for name, command in {
            "ctest": ["ctest", "--version"], "cmake": ["cmake", "--version"],
            "conan": ["conan", "--version"], "xcode": ["xcodebuild", "-version"],
            "sdk": ["xcrun", "--sdk", "macosx", "--show-sdk-build-version"],
            "apple_clang": ["xcrun", "clang++", "--version"],
        }.items()},
        "ninja": {"path": shutil.which("ninja"), "version": checked_output(["ninja", "--version"])}
                 if shutil.which("ninja") else None,
        "python": sys.version,
        "unicorn": version("unicorn"),
        "build_workers": env["CMAKE_BUILD_PARALLEL_LEVEL"],
        "selected_environment": {name: env.get(name) for name in (
            "LLVM_DIR", "LLVM_CONFIG", "ASAN_OPTIONS", "UBSAN_OPTIONS", "LSAN_OPTIONS",
        )},
    })
    shutil.copyfile(build / "CMakeCache.txt", setup_dir / "CMakeCache.txt")


def memory_snapshot():
    return {"vm_stat": capture(["/usr/bin/vm_stat"], timeout=4),
            "swap_usage": capture(["/usr/sbin/sysctl", "-n", "vm.swapusage"], timeout=4)}


def record_memory(measurements):
    memory = memory_snapshot()
    for name, result in memory.items():
        if result["exit"] != 0 or not result["stdout"].strip():
            measurements["sample_errors"].append(f"{name}: {result['stderr'] or 'no measurement'}")
    return memory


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
    try:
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
                        sample["memory"] = record_memory(measurements)
                        next_memory_sample = seconds + 10
                    trace.write(json.dumps(sample, separators=(",", ":")) + "\n")
                    measurements["process_samples"] += 1
                except OBSERVATION_ERRORS as error:
                    measurements["sample_errors"].append(str(error))
                if done.wait(0.25):
                    return
    except OSError as error:
        measurements["sample_errors"].append(f"writing the process trace: {error}")


def observe_cleanup(root, known):
    found = process_family(root, known)
    survivors = found
    until = time.monotonic() + 5
    while survivors and time.monotonic() < until:
        time.sleep(0.25)
        survivors = process_family(root, known)
    return {"at_exit": found, "after_settling": survivors}


def signal_group(process, sig):
    try:
        os.killpg(process.pid, sig)
    except ProcessLookupError:
        pass


def reap_trial(process):
    signal_group(process, signal.SIGTERM)
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    signal_group(process, signal.SIGKILL)
    return process.wait(timeout=5)


def run_ctest(build, evidence, workers, profile=False):
    result = evidence / "required-tests.xml"
    command = OFFLINE + ctest_command(build) + ["--parallel", str(workers), "--verbose", "--output-on-failure",
                                               "--test-output-size-passed", "1048576", "--test-output-size-failed", "1048576",
                                               "--output-junit", str(result)]
    measurements = {"command": command, "workers": workers, "process_samples": 0, "sample_errors": [],
                    "peak_rss": {"rss_kib": 0}, "timed_out": False}
    measurements["memory_before"] = record_memory(measurements)
    known = {}
    done = threading.Event()
    env = os.environ | {"CTEST_PARALLEL_LEVEL": str(workers), "FORGE_TEST_PROVISIONING": "1"}
    env.update(FORGE_TEST_RUN_ID=process_policy.digest(str(evidence.resolve())),
               FORGE_MEMORY_EVENT_CONFIGURATION=build.name,
               FORGE_MEMORY_EVENT_EVIDENCE=str(evidence / "memory-events.json"))
    if profile:
        directory = evidence / "integration-profile"
        directory.mkdir()
        env["FORGE_CTEST_PROFILE_DIR"] = str(directory)
        env["CCACHE_STATSLOG"] = str(evidence / "ccache-stats.log")
        env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(ROOT / "tools/ctest_profile"), env.get("PYTHONPATH"))))
    with (evidence / "ctest.log").open("wb") as log:
        started = time.monotonic()
        subprocess_args = dict(cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        with subprocess.Popen(command, **subprocess_args) as process:
            worker = threading.Thread(target=sample_processes, args=(process.pid, started, known, done,
                                      measurements, evidence / "processes.jsonl.gz"))
            worker.start()
            try:
                measurements["ctest_exit"] = process.wait(timeout=TRIAL_TIMEOUT)
            except subprocess.TimeoutExpired:
                measurements["timed_out"] = True
                measurements["ctest_exit"] = reap_trial(process)
            except BaseException:
                reap_trial(process)
                raise
            finally:
                measurements["seconds"] = round(time.monotonic() - started, 3)
                done.set()
                worker.join()
            try:
                measurements["cleanup"] = observe_cleanup(process.pid, known)
                if any(child["group"] == process.pid for child in measurements["cleanup"]["after_settling"]):
                    reap_trial(process)
            except OBSERVATION_ERRORS as error:
                measurements["cleanup_error"] = str(error)
    measurements["memory_after"] = record_memory(measurements)
    write_json(evidence / "resources.json", measurements)
    return measurements


def trial_dir(evidence, round_id, workers):
    return evidence / f"round-{round_id}" / f"jobs-{workers}"


def measure(build, evidence, round_id, order, profile=False):
    fixture_root = build / "fixtures" / "Debug"
    if fixture_root.resolve() != fixture_root:
        raise ValueError(f"Qualification requires a fixture directory without symlinks: {fixture_root}")
    ctest_logs = build / "Testing" / "Temporary"
    for workers in order:
        trial = trial_dir(evidence, round_id, workers)
        reject_unowned(ctest_logs)
        reject_unowned(fixture_root)
        reject_unowned(trial)
        trial.mkdir(parents=True)
        current = json.loads(checked_output(ctest_command(build) + ["--show-only=json-v1"]))
        commands = configured_commands(current["tests"], build.name)
        if commands != configured_commands(read_json(evidence / "setup/inventory.json")["tests"], build.name):
            raise ValueError("native process commands changed after setup")
        if fixture_root.is_dir():
            shutil.rmtree(fixture_root)
        for log in ctest_logs.glob("Last*.log"):
            log.unlink()

        measurements = run_ctest(build, trial, workers, profile)
        for log in ctest_logs.glob("Last*.log"):
            shutil.copyfile(log, trial / log.name)
        reject_unowned(build)
        if measurements.get("cleanup", {}).get("after_settling") != [] or measurements.get("cleanup_error"):
            raise RuntimeError(f"Could not verify clean subprocess exit. See {trial / 'resources.json'}")
        with (trial / "ctest.log").open(encoding="utf-8", errors="replace") as log:
            findings = "".join(line for line in log if SANITIZER.search(line))
        (trial / "sanitizer.log").write_text(findings, encoding="utf-8")
        write_json(trial / "fixtures.json", manifest(fixture_root))
        write_json(trial / "build-identity.json", build_identity(build))
        try:
            observation = junit_evidence(trial / "required-tests.xml")
            cases = ElementTree.parse(trial / "required-tests.xml").findall(".//testcase")
            process_policy.results(cases, commands=commands, preset=build.name, run=process_policy.digest(str(trial.resolve())))
        except (OSError, ElementTree.ParseError, KeyError, ValueError) as error:
            observation = {"junit_error": str(error)}
        observation["metadata"] = capture(OFFLINE + [str(build / "forge"), "inspect",
                                                      str(fixture_root / "metadata.exe"), "--strict"], timeout=30)
        write_json(trial / "behavior.json", observation)
        print(f"{build.name} round {round_id} at {workers}: {measurements['seconds']}s, "
              f"CTest exit {measurements['ctest_exit']}, "
              f"sampled peak RSS {measurements['peak_rss']['rss_kib'] / 1024:.1f} MiB", flush=True)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_trial(trial, commands, preset):
    data = {"errors": []}
    for name in ("behavior", "resources", "fixtures", "build-identity"):
        try:
            value = read_json(trial / f"{name}.json")
            if not isinstance(value, dict):
                raise ValueError(f"{name}.json must contain an object")
            data[name] = value
        except (OSError, ValueError) as error:
            data["errors"].append(str(error))
    try:
        junit = junit_evidence(trial / "required-tests.xml")
        cases = ElementTree.parse(trial / "required-tests.xml").findall(".//testcase")
        process_policy.results(cases, commands=commands, preset=preset, run=process_policy.digest(str(trial.resolve())))
        for field in junit:
            if junit[field] != data.get("behavior", {}).get(field):
                raise ValueError(f"{trial}: JUnit and behavior evidence disagree on {field}")
        if (trial / "ctest.log").stat().st_size == 0:
            raise ValueError(f"{trial}: CTest output is empty")
    except (OSError, ElementTree.ParseError, KeyError, ValueError) as error:
        data["errors"].append(str(error))
    try:
        data["sanitizer_clean"] = (trial / "sanitizer.log").stat().st_size == 0
    except OSError as error:
        data["errors"].append(str(error))
    try:
        data["process_trace"] = (trial / "processes.jsonl.gz").stat().st_size > 0
    except OSError:
        data["process_trace"] = False
    return data


def summarize_trial(data, baseline, inventory, identity, round_id, workers):
    observed = data.get("behavior", {})
    expected = baseline.get("behavior", {})
    resources = data.get("resources", {})
    cases = observed.get("cases", [])
    behavior = observed.get("behavior", {})
    metadata = observed.get("metadata", {})
    failed = sum(failure or error or (status != "run" and not skipped)
                 for _, status, failure, skipped, error in cases)
    fixtures = data.get("fixtures")
    checks = {
        "inventory": sorted(case[0] for case in cases) == inventory,
        "outcomes": bool(cases) and cases == expected.get("cases") and failed == 0,
        "oracles": observed.get("missing_oracles") == [],
        "deterministic_behavior": set(behavior) == set(BEHAVIOR_TESTS) and all(behavior.values())
                                  and behavior == expected.get("behavior")
                                  and metadata.get("exit") == 0 and bool(metadata.get("stdout"))
                                  and metadata == expected.get("metadata"),
        "fixtures": bool(fixtures) and fixtures == baseline.get("fixtures"),
        "binaries": bool(identity) and data.get("build-identity") == identity,
        "sanitizer_diagnostics": data.get("sanitizer_clean") is True,
        "process_cleanup": resources.get("cleanup", {}).get("after_settling") == []
                           and not resources.get("cleanup_error"),
    }
    complete_samples = (data["process_trace"] and resources.get("process_samples", 0) > 0
                        and resources.get("peak_rss", {}).get("rss_kib", 0) > 0
                        and resources.get("sample_errors") == [])
    errors = list(data["errors"])
    if "junit_error" in observed:
        errors.append(observed["junit_error"])
    return {
        "round": round_id, "workers": workers, "seconds": resources.get("seconds"),
        "peak_rss_kib": resources.get("peak_rss", {}).get("rss_kib"),
        "ctest_exit": resources.get("ctest_exit"), "timed_out": resources.get("timed_out"),
        "cases": len(cases), "pass": sum(status == "run" and not (failure or skipped or error)
                                       for _, status, failure, skipped, error in cases),
        "skip": sum(skipped for _, _, _, skipped, _ in cases), "fail": failed,
        "tests_failed": failed > 0 or resources.get("ctest_exit") not in (0, None),
        "checks": checks, "resource_measurement_complete": complete_samples,
        "evidence_errors": errors, "sample_errors": resources.get("sample_errors", []),
    }


def trial_passed(row):
    return (row["ctest_exit"] == 0 and not row["timed_out"] and not row["tests_failed"]
            and row["seconds"] is not None and not row["evidence_errors"]
            and row["resource_measurement_complete"] and all(row["checks"].values()))


def compare(evidence, plan):
    tests = read_json(evidence / "setup/inventory.json")["tests"]
    commands = configured_commands(tests, plan["preset"])
    inventory = sorted(test["name"] for test in tests)
    identity = read_json(evidence / "setup/build-identity.json")
    baseline = read_trial(trial_dir(evidence, 1, 1), commands, plan["preset"])
    rows = []
    for round_id, order in enumerate(plan["rounds"], 1):
        for workers in order:
            trial = read_trial(trial_dir(evidence, round_id, workers), commands, plan["preset"])
            rows.append(summarize_trial(trial, baseline, inventory, identity, round_id, workers))

    serial = {row["round"]: row for row in rows if row["workers"] == 1}
    baseline_passed = all(trial_passed(row) for row in serial.values())
    levels = []
    for workers in sorted(set(plan["rounds"][0])):
        group = [row for row in rows if row["workers"] == workers]
        times = [row["seconds"] for row in group if row["seconds"] is not None]
        qualified = baseline_passed and all(trial_passed(row) for row in group)
        beats_serial = None
        if qualified and workers != 1:
            beats_serial = all(row["seconds"] < serial[row["round"]]["seconds"] for row in group)
        levels.append({
            "workers": workers, "qualified": qualified, "beats_serial_each_round": beats_serial,
            "median_seconds": statistics.median(times) if len(times) == len(group) else None,
        })
    write_json(evidence / "comparison.json", {"preset": plan["preset"], "runs": rows, "levels": levels})
    for level in levels:
        print(f"{plan['preset']} workers={level['workers']} qualified={level['qualified']} "
              f"median_seconds={level['median_seconds']}")
    return all(level["qualified"] for level in levels)


def worker_counts(value):
    counts = value.split(",")
    if any(not re.fullmatch(r"[1-9][0-9]{0,9}", count) or int(count) > 2147483647 for count in counts):
        raise argparse.ArgumentTypeError("worker counts must be comma-separated positive decimal integers")
    workers = tuple(int(count) for count in counts)
    if 1 not in workers or len(set(workers)) != len(workers):
        raise argparse.ArgumentTypeError("include the serial baseline (1) and list each worker count once")
    return workers


def trial_schedule(workers, repetitions):
    # Rotate the starting count to vary trial position while preserving reproducibility.
    schedule = []
    for round_index in range(repetitions):
        offset = round_index % len(workers)
        schedule.append([*workers[offset:], *workers[:offset]])
    return schedule


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("preset", choices=("dev", "sanitize"))
    parser.add_argument("--workers", type=worker_counts)
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--profile-integration", action="store_true", help="record per-process integration timings during measurement")
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--phase", choices=("validate", "setup", "measure", "compare"), help=argparse.SUPPRESS)
    parser.add_argument("--round", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.phase in (None, "validate", "setup"):
        if args.workers is None or args.repetitions < 1:
            parser.error("provide --workers and at least one repetition")
    if args.phase == "validate":
        if args.repetitions > 3 or max(args.workers) > 4:
            parser.error("hosted qualification allows at most four workers and three repetitions")
        return 0
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        parser.error("Native qualification requires Darwin arm64")
    build = (Path(os.environ.get("BUILD_ROOT") or ROOT / "build") / args.preset).resolve()
    evidence = args.evidence_dir.resolve()
    if build == evidence or build in evidence.parents:
        parser.error("keep evidence outside the preset's build directory")
    try:
        reject_publication(evidence / "comparison.json")
        if args.phase != "compare":
            reject_unowned(build)
        if args.phase in (None, "setup"):
            schedule = trial_schedule(args.workers, args.repetitions)
            setup(build, evidence, args.preset, schedule)
        plan = read_json(evidence / "setup/plan.json")
        if plan["preset"] != args.preset or plan["build"] != str(build):
            raise ValueError("The evidence directory belongs to a different preset or build")
        if args.phase == "measure":
            if args.round is None or not 1 <= args.round <= len(plan["rounds"]):
                parser.error("select a round from the recorded plan")
            measure(build, evidence, args.round, plan["rounds"][args.round - 1], args.profile_integration)
        if args.phase is None:
            try:
                for round_id, order in enumerate(plan["rounds"], 1):
                    measure(build, evidence, round_id, order, args.profile_integration)
            except MEASUREMENT_ERRORS as error:
                print(f"Qualification interrupted: {error}", file=sys.stderr)
                compare(evidence, plan)
                return 1
        if args.phase in (None, "compare"):
            return 0 if compare(evidence, plan) else 1
        return 0
    except MEASUREMENT_ERRORS as error:
        print(f"Qualification failed: {error}. Evidence: {evidence}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
