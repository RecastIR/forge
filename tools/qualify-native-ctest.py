#!/usr/bin/env python3
"""Build once and qualify CTest concurrency on Apple Silicon."""

import argparse
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import sys
from xml.etree import ElementTree

from native_oracles import BEHAVIOR_TESTS, configured_commands, junit_evidence, process as process_policy


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cmake"))
from build_guard import reject_publication, reject_unowned
from trial_owner import Stops, TrialOwner
from trial_reservation import Reservation, locked
from trial_sampling import Sampler
import trial_evidence as verifier

OFFLINE = ["/usr/bin/sandbox-exec", "-p", '(version 1)(allow default)(deny network-outbound (remote ip "*:*"))']
SANITIZER = re.compile(r"AddressSanitizer|UndefinedBehaviorSanitizer|LeakSanitizer|runtime error:", re.IGNORECASE)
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

    env = os.environ.copy()
    env["FORGE_QUALIFICATION_TRIAL"] = "1"
    env["CMAKE_BUILD_PARALLEL_LEVEL"] = env.get("CMAKE_BUILD_PARALLEL_LEVEL") or "3"
    env["FORGE_CI_TIMING_FILE"] = str(setup_dir / "build-stages.tsv")
    (setup_dir / "build-stages.tsv").write_text("stage\tseconds\texit_code\n", encoding="utf-8")
    command = OFFLINE + ["make", "build", f"PRESET={preset}", "CONFIG=Debug", "BUILD_TESTING=ON",
                         f"BUILD_DIR={build}"]
    with (setup_dir / "build.log").open("wb") as log:
        subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    with locked(build, evidence):
        finish_setup(build, setup_dir, preset, schedule, env)


def finish_setup(build, setup_dir, preset, schedule, env):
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
    write_json(setup_dir / "plan.json", {
        "schema": verifier.SCHEMA, "preset": preset, "build": str(build), "rounds": schedule,
        "inputs": {name: digest(setup_dir / name) for name in ("inventory.json", "build-identity.json", "environment.json")},
    })


def validate_plan(evidence, plan):
    verifier.fields(plan, "schema preset build rounds inputs")
    if plan["schema"] != verifier.SCHEMA:
        raise ValueError("use the original reader for historical trials")
    rounds = plan["rounds"]
    if (type(rounds) is not list or not rounds or type(rounds[0]) is not list or 1 not in rounds[0]
            or not all(verifier.integer(n, 1, 2147483647) for n in rounds[0])
            or len(set(rounds[0])) != len(rounds[0])
            or not verifier.exact(rounds, trial_schedule(rounds[0], len(rounds)))):
        raise ValueError("invalid qualification schedule")
    expected = {name: digest(evidence / "setup" / name)
                for name in ("inventory.json", "build-identity.json", "environment.json")}
    if plan["inputs"] != expected:
        raise ValueError("changed qualification setup")


def binding(plan, trial, round_id, workers):
    return dict(plan=process_policy.digest(plan), preset=plan["preset"], run=process_policy.digest(str(trial.resolve())),
                round=round_id, workers=workers, command=trial_command(Path(plan["build"]), trial, workers))


def trial_command(build, evidence, workers):
    result = evidence / "required-tests.xml"
    return OFFLINE + ctest_command(build) + [
        "--parallel", str(workers), "--verbose", "--output-on-failure", "--test-output-size-passed", "1048576",
        "--test-output-size-failed", "1048576", "--output-junit", str(result)]


def run_ctest(build, evidence, key, stops, profile=False):
    trace = evidence / "processes.jsonl.gz"
    sampler = Sampler(trace, dict(schema=verifier.SCHEMA, binding=key))
    sampler.memory("memory_before")
    env = os.environ | {"CTEST_PARALLEL_LEVEL": str(key["workers"]), "FORGE_TEST_PROVISIONING": "1"}
    env.update(FORGE_TEST_RUN_ID=key["run"], FORGE_MEMORY_EVENT_CONFIGURATION=build.name,
               FORGE_MEMORY_EVENT_EVIDENCE=str(evidence / "memory-events.json"))
    if profile:
        directory = evidence / "integration-profile"
        directory.mkdir()
        env["FORGE_CTEST_PROFILE_DIR"] = str(directory)
        env["CCACHE_STATSLOG"] = str(evidence / "ccache-stats.log")
        env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(ROOT / "tools/ctest_profile"), env.get("PYTHONPATH"))))
    owner = TrialOwner(stops)
    try:
        with (evidence / "ctest.log").open("xb") as log:
            row = owner.run(key["command"], env, log, ROOT, sampler)
    finally:
        sampler.stop()
    receipt = dict(schema=verifier.SCHEMA, binding=key, owner=row, attempts=sampler.attempts,
                   trace_sha256=digest(trace) if sampler.data["trace_closed"] else None)
    write_json(evidence / "retirement.json", receipt)
    outcome = verifier.replay(row)
    sampler.memory("memory_after")
    resources = dict(sampler.data, schema=verifier.SCHEMA, binding=key, seconds=round(row["execution_ns"] / 1e9, 3),
                     ctest_exit=outcome.code, timed_out=row["primary"] == "timeout",
                     guest="unconfirmed", disposition="partial")
    write_json(evidence / "resources.json", resources)


def assessment(trial, key):
    receipt = read_json(trial / "retirement.json")
    resources = read_json(trial / "resources.json")
    return resources, receipt, verifier.validate_resources(trial, resources, receipt, key)


def trial_dir(evidence, round_id, workers):
    return evidence / f"round-{round_id}" / f"jobs-{workers}"


def ready(name):
    if path := os.environ.get("GITHUB_OUTPUT"):
        reject_publication(path)
        with open(path, "a", encoding="utf-8") as stream:
            print(f"{name}=true", file=stream)


def measure(build, evidence, round_id, order, profile=False):
    with Stops() as stops, locked(build, evidence):
        plan = read_json(evidence / "setup/plan.json")
        validate_plan(evidence, plan)
        if (plan["build"] != str(build) or plan["preset"] != build.name or not 1 <= round_id <= len(plan["rounds"])
                or order != plan["rounds"][round_id - 1]):
            raise ValueError("wrong measurement request")
        for workers in order:
            if stops.requested:
                raise RuntimeError("qualification cancelled")
            measure_one(build, evidence, plan, round_id, workers, stops, profile)
            ready(f"trial_{workers}")
            if stops.requested:
                raise RuntimeError("qualification cancelled")


def measure_one(build, evidence, plan, round_id, workers, stops, profile):
    trial = trial_dir(evidence, round_id, workers)
    fixtures = build / "fixtures/Debug"
    logs = build / "Testing/Temporary"
    for path in (build, evidence, trial, logs, fixtures):
        reject_unowned(path)
        if path.resolve() != path:
            raise ValueError(f"qualification requires a physical path: {path}")
    trial.mkdir(parents=True)
    key = binding(plan, trial, round_id, workers)
    claim = Reservation(build, evidence)
    current = verifier.decode(checked_output(ctest_command(build) + ["--show-only=json-v1"]))
    commands = configured_commands(current["tests"], build.name)
    if commands != configured_commands(read_json(evidence / "setup/inventory.json")["tests"], build.name):
        raise ValueError("native process commands changed after setup")
    claim.verify()
    if fixtures.is_dir():
        shutil.rmtree(fixtures)
    for log in logs.glob("Last*.log"):
        log.unlink()

    run_ctest(build, trial, key, stops, profile)
    resources, receipt, result = assessment(trial, key)
    outcome = result.owner
    if outcome.pid is None and result.observers_closed:
        claim.release()
        raise RuntimeError(f"Trial did not start. See {trial / 'retirement.json'}")
    if not result.safe:
        raise RuntimeError(f"Unconfirmed trial retirement. Preserve {build} and {trial}")
    claim.verify()
    resources["guest"] = "marker_absent"
    collect(build, trial, fixtures, logs, commands, key)
    claim.verify()
    resources["disposition"] = "settled"
    write_json(trial / "resources.json", resources)
    settled, _, checked = assessment(trial, key)
    if not checked.safe or settled["disposition"] != "settled":
        raise RuntimeError("unconfirmed settled trial")
    claim.release()
    print(f"{build.name} round {round_id} at {workers}: {resources['seconds']}s, "
          f"primary {receipt['owner']['primary']}, CTest exit {outcome.code}, "
          f"sampled peak RSS {resources['peak_rss']['rss_kib'] / 1024:.1f} MiB", flush=True)
    if outcome.cancelled or receipt["owner"]["primary"] == "exception":
        raise RuntimeError("qualification interrupted")


def collect(build, trial, fixture_root, ctest_logs, commands, key):
    for log in ctest_logs.glob("Last*.log"):
        shutil.copyfile(log, trial / log.name)
    with (trial / "ctest.log").open(encoding="utf-8", errors="replace") as log:
        findings = "".join(line for line in log if SANITIZER.search(line))
    (trial / "sanitizer.log").write_text(findings, encoding="utf-8")
    write_json(trial / "fixtures.json", manifest(fixture_root))
    write_json(trial / "build-identity.json", build_identity(build))
    try:
        observation = junit_evidence(trial / "required-tests.xml")
        cases = ElementTree.parse(trial / "required-tests.xml").findall(".//testcase")
        process_policy.results(cases, commands=commands, preset=build.name, run=key["run"])
    except (OSError, ElementTree.ParseError, KeyError, ValueError) as error:
        observation = {"junit_error": str(error)}
    observation["metadata"] = capture(OFFLINE + [str(build / "forge"), "inspect",
                                                  str(fixture_root / "metadata.exe"), "--strict"], timeout=30)
    write_json(trial / "behavior.json", observation)


def read_json(path):
    return verifier.decode(path.read_text(encoding="utf-8"))


def read_trial(trial, commands, preset, key):
    data = {"errors": [], "complete": False, "clean": False, "safe": False}
    try:
        resources, receipt, result = assessment(trial, key)
        outcome = result.owner
        data.update(resources=resources, complete=result.complete, primary=receipt["owner"]["primary"],
                    retired=outcome.retired)
        if resources["disposition"] != "settled":
            if any(trial.glob("Last*.log")) or any((trial / name).exists() for name in
                    ("fixtures.json", "build-identity.json", "behavior.json", "sanitizer.log")):
                raise ValueError("partial trial claims final artifacts")
            return data
        data["clean"] = (outcome.retired and not outcome.cancelled and not outcome.forced
                         and receipt["owner"]["execution_ns"] <= 1500 * 1_000_000_000)
        data["safe"] = result.safe
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError) as error:
        data["errors"].append(f"trial evidence: {error}")
        return data
    for name in ("behavior", "fixtures", "build-identity"):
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
        "process_cleanup": data["clean"],
    }
    complete_samples = data["complete"]
    errors = list(data["errors"])
    if "junit_error" in observed:
        errors.append(observed["junit_error"])
    return {
        "primary": data.get("primary"), "retired": data.get("retired"), "safe": data["safe"],
        "family_clear": resources.get("family_clear"),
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
    return (row["safe"] and row["retired"] is True and row["primary"] == "exit" and row["ctest_exit"] == 0
            and not row["timed_out"] and not row["tests_failed"] and row["seconds"] is not None and not row["evidence_errors"]
            and row["resource_measurement_complete"] and all(row["checks"].values()))


def compare(evidence, plan):
    with locked(Path(plan["build"]), evidence):
        validate_plan(evidence, plan)
        reject_publication(evidence / "comparison.json")
        for round_id, order in enumerate(plan["rounds"], 1):
            for workers in order:
                reject_unowned(trial_dir(evidence, round_id, workers))
        return compare_locked(evidence, plan)


def compare_locked(evidence, plan):
    def read(round_id, workers):
        trial = trial_dir(evidence, round_id, workers)
        return read_trial(trial, commands, plan["preset"], binding(plan, trial, round_id, workers))

    tests = read_json(evidence / "setup/inventory.json")["tests"]
    commands = configured_commands(tests, plan["preset"])
    inventory = sorted(test["name"] for test in tests)
    identity = read_json(evidence / "setup/build-identity.json")
    baseline = read(1, 1)
    rows = []
    for round_id, order in enumerate(plan["rounds"], 1):
        for workers in order:
            trial = read(round_id, workers)
            summary = summarize_trial(trial, baseline, inventory, identity, round_id, workers)
            key = binding(plan, trial_dir(evidence, round_id, workers), round_id, workers)
            rows.append(dict(summary, binding=key))

    serial = {row["round"]: row for row in rows if row["workers"] == 1}
    safe = all(row["safe"] for row in rows)
    baseline_passed = safe and all(trial_passed(row) for row in serial.values())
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
    reject_publication(evidence / "comparison.json")
    write_json(evidence / "comparison.json", dict(schema=verifier.SCHEMA, preset=plan["preset"], runs=rows, levels=levels))
    if safe:
        ready("comparison")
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
    requested = Path(os.environ.get("BUILD_ROOT") or ROOT / "build") / args.preset
    build = requested.resolve()
    evidence = args.evidence_dir.resolve()
    if build == evidence or build in evidence.parents or evidence in build.parents:
        parser.error("keep evidence outside the preset's build directory")
    try:
        reject_unowned(requested)
        reject_publication(args.evidence_dir / "comparison.json")
        reject_unowned(build)
        reject_unowned(evidence)
        if args.phase in (None, "setup"):
            schedule = trial_schedule(args.workers, args.repetitions)
            setup(build, evidence, args.preset, schedule)
        plan = read_json(evidence / "setup/plan.json")
        validate_plan(evidence, plan)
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
                return 1
        if args.phase in (None, "compare"):
            return 0 if compare(evidence, plan) else 1
        return 0
    except MEASUREMENT_ERRORS as error:
        print(f"Qualification failed: {error}. Evidence: {evidence}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
