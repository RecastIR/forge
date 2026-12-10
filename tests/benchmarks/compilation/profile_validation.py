#!/usr/bin/env python3
"""Measure existing BUILD validation suites; never runs compilation experiments.

Each planned repetition runs in a fresh process. Instrumented suite time and
whole-process time are separate; failed and timed-out attempts remain evidence.
This is an investigation tool, not a validation cache or a performance gate.
"""

import argparse
import ast
from collections import Counter
import cProfile
import functools
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import runpy
import subprocess
import sys
import tempfile
import time
import traceback
import unittest
from zipfile import ZipFile

from profile_ownership import AttemptOwner, install_worker


ROOT = Path(__file__).resolve().parents[3]
SUITES = {"summary": "test_summary.py", "historical": "test_historical_evidence.py"}
DIRECTORY = Path("tests/benchmarks/compilation")
OPERATIONS = {
    "summarize": ("summarize", "validate_row", "digest"),
    "contracts": ("resolve_contract",),
    "verify": ("verify_capture", "historical", "reconcile_ledger"),
    "inventory": ("inspect_inventory",),
    "validate_observations": ("validate_run",),
    "validate_calibration": ("validate_calibrations",),
}


def write_json(path, value):
    """Publish one complete observation while preserving any earlier report."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=path.name + ".", suffix=".tmp", delete=False) as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n",
                             encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def inventory(repository):
    """Inventory immutable archive inputs and validator sources outside timing."""
    repository = Path(repository).resolve()
    sources = sorted((repository / DIRECTORY).glob("*.py"))
    sources.extend(repository / name for name in
                   ("docs/research/evidence_revisions.py", "tests/CMakeLists.txt", ".github/workflows/ci.yml",
                    ".github/workflows/compilation-scalability-native.yml",
                    "docs/research/compilation-scalability/execution-ledger.json"))
    tree = ast.parse((repository / DIRECTORY / "contracts.py").read_text())
    declarations = [(target.id, node.value) for node in tree.body if isinstance(node, ast.Assign)
                    for target in node.targets if isinstance(target, ast.Name)
                    and (target.id == "SOURCE_CONTRACT" or target.id.endswith("_SOURCE_CONTRACT"))]
    if sum(name == "SOURCE_CONTRACT" for name, _ in declarations) != 1:
        raise ValueError("expected exactly one SOURCE_CONTRACT declaration for the input inventory")
    source_contracts = {}
    for name, declaration in declarations:
        if name in source_contracts or not isinstance(declaration, ast.Dict):
            raise ValueError("source contracts must be unique dictionary declarations")
        source_contract = {}
        for key, value in zip(declaration.keys, declaration.values):
            if key is None:
                if not isinstance(value, ast.Name) or value.id not in source_contracts:
                    raise ValueError("source contracts must unpack preceding source contract declarations")
                source_contract.update(source_contracts[value.id])
            else:
                source_contract[ast.literal_eval(key)] = ast.literal_eval(value)
        if not all(isinstance(path, str) for path in source_contract):
            raise ValueError("SOURCE_CONTRACT must map repository paths to source identities")
        source_contracts[name] = source_contract
    # Synthetic source-binding fixtures copy these current files into temporary
    # histories. Inventory every declared version, including inherited baseline
    # and BUILD.1a paths, without importing code or duplicating the path list.
    for name in set().union(*source_contracts.values()):
        path = repository / name
        if Path(name).is_absolute() or ".." in Path(name).parts or not path.resolve().is_relative_to(repository):
            raise ValueError("SOURCE_CONTRACT path escapes the repository: " + name)
        sources.append(path)
    archives = []
    for path in sorted((repository / "docs/research/compilation-scalability").glob("native-*.zip")):
        with ZipFile(path) as archive:
            members = [member for member in archive.infolist() if not member.is_dir()]
        archives.append({"path": path.relative_to(repository).as_posix(), "sha256": digest(path),
                         "archive_bytes": path.stat().st_size, "files": len(members),
                         "uncompressed_bytes": sum(member.file_size for member in members)})
    return {"sources_sha256": {path.relative_to(repository).as_posix(): digest(path) for path in sorted(set(sources))},
            "archives": archives,
            "scope": "Available retained native archives; operation counts describe which validation ran. "
                     "Archive inventory is not a count of filesystem reads or bytes actually processed."}


def git_identity(repository):
    def query(*arguments):
        return subprocess.run(["git", "-C", str(repository), *arguments], check=True,
                              capture_output=True, text=True, timeout=5).stdout.strip()
    return {"head": query("rev-parse", "HEAD"), "worktree_status": query("status", "--porcelain")}


def input_identity(repository):
    # Worktree status is context, not an identity: an edit to an unrelated
    # document must not invalidate the measured validator's source snapshot.
    return {"head": git_identity(repository)["head"], "inventory": inventory(repository),
            "profiler_sha256": digest(__file__)}


def identity_digest(identity):
    return hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def git_operation(command):
    if not isinstance(command, (tuple, list)) or not command or Path(str(command[0])).name != "git":
        return None
    index = 1
    while index < len(command):
        value = str(command[index])
        if value in {"-C", "-c", "--git-dir", "--work-tree"}:
            index += 2
        elif value.startswith("-"):
            index += 1
        else:
            return value
    return "unknown"


def observe_timing(function, destination, **identity):
    """Retain elapsed/CPU observations on both ordinary and exceptional returns."""
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    children_before = child.ru_utime + child.ru_stime
    cpu_before, started = time.process_time(), time.perf_counter()
    try:
        return function()
    finally:
        elapsed, cpu = time.perf_counter() - started, time.process_time() - cpu_before
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        destination.append({**identity, "wall_seconds": elapsed, "self_cpu_seconds": cpu,
                            "children_cpu_seconds": child.ru_utime + child.ru_stime - children_before})


def instrument_tests(tests):
    """Observe the existing unittest order and fixtures; never choose outcomes."""
    observations = {"loaded_ids": [], "executed_ids": [], "tests": [],
                    "class_fixtures": [], "collection": []}
    active = []
    instrumented_classes = set()
    fixture_descriptors = {}
    original_case_run = unittest.TestCase.run

    def case_run(case, *arguments, **keywords):
        # Infrastructure controls may execute a failing fixture through a
        # private TestResult. That work belongs to the outer required test.
        if active:
            return original_case_run(case, *arguments, **keywords)
        record = {"id": case.id(), "phases": []}
        observations["executed_ids"].append(record["id"])
        active.append((case, record))
        try:
            return observe_timing(lambda: original_case_run(case, *arguments, **keywords),
                                  observations["tests"], **record)
        finally:
            active.pop()

    unittest.TestCase.run = case_run
    for attribute, phase in (("_callSetUp", "setup"), ("_callTestMethod", "body"),
                             ("_callTearDown", "teardown"), ("doCleanups", "cleanup")):
        original = getattr(unittest.TestCase, attribute)

        @functools.wraps(original)
        def call(case, *arguments, _original=original, _phase=phase, **keywords):
            # A manually borrowed fixture's doCleanups belongs to the active
            # test's cleanup phase; it is not another executed test or phase.
            if not active or active[-1][0] is not case:
                return _original(case, *arguments, **keywords)
            return observe_timing(lambda: _original(case, *arguments, **keywords),
                                  active[-1][1]["phases"], phase=_phase)

        setattr(unittest.TestCase, attribute, call)

    collecting = False
    for attribute in ("loadTestsFromNames", "loadTestsFromModule"):
        original = getattr(unittest.TestLoader, attribute)

        @functools.wraps(original)
        def collect(loader, *arguments, _original=original, _method=attribute, **keywords):
            nonlocal collecting
            if collecting:
                return _original(loader, *arguments, **keywords)
            collecting = True
            try:
                return observe_timing(lambda: _original(loader, *arguments, **keywords),
                                      observations["collection"], method=_method)
            finally:
                collecting = False

        setattr(unittest.TestLoader, attribute, collect)
    original_run = unittest.TextTestRunner.run

    def inventory(suite):
        if isinstance(suite, unittest.TestSuite):
            for item in suite:
                yield from inventory(item)
        else:
            yield suite

    def run(runner, suite):
        cases = list(inventory(suite))
        observations["loaded_ids"].extend(case.id() for case in cases)
        tests["loaded"] += suite.countTestCases()
        for cls in dict.fromkeys(type(case) for case in cases):
            if cls in instrumented_classes:
                continue
            instrumented_classes.add(cls)
            for name in ("setUpClass", "tearDownClass", "doClassCleanups"):
                descriptor = next(vars(base)[name] for base in cls.__mro__ if name in vars(base))
                # An inherited wrapper must retain the original descriptor,
                # not a method already bound to the instrumented parent class.
                if isinstance(descriptor, classmethod) and descriptor.__func__ in fixture_descriptors:
                    descriptor = fixture_descriptors[descriptor.__func__]

                def fixture(_cls, *arguments, _descriptor=descriptor, _phase=name, **keywords):
                    method = _descriptor.__get__(None, _cls) if hasattr(_descriptor, "__get__") else _descriptor
                    return observe_timing(lambda: method(*arguments, **keywords),
                                          observations["class_fixtures"],
                                          class_id=f"{_cls.__module__}.{_cls.__qualname__}", phase=_phase)

                fixture_descriptors[fixture] = descriptor
                setattr(cls, name, classmethod(fixture))
        result = original_run(runner, suite)
        tests["run"] += result.testsRun
        tests["failures"] += len(result.failures)
        tests["errors"] += len(result.errors)
        tests["skipped"] += len(result.skipped)
        tests["unexpected_successes"] += len(result.unexpectedSuccesses)
        return result

    unittest.TextTestRunner.run = run
    return observations


def instrument(directory, counters, tests):
    """Count selected boundaries, including imported aliases, without tracing every call."""
    modules = {name: importlib.import_module(name) for name in OPERATIONS
               if (directory / (name + ".py")).is_file()}
    replacements = {}
    for name, module in modules.items():
        for attribute in OPERATIONS[name]:
            function = getattr(module, attribute, None)
            if function is None:
                continue

            @functools.wraps(function)
            def counted(*args, _function=function, _name=name + "." + attribute, **kwargs):
                counters[_name] += 1
                return _function(*args, **kwargs)

            replacements[function] = counted
    for module in modules.values():
        for name, value in list(vars(module).items()):
            if callable(value) and value in replacements:
                setattr(module, name, replacements[value])

    return instrument_tests(tests)


def usage_delta(before, after):
    multiplier = 1 if sys.platform == "darwin" else 1024
    return {"user_seconds": after.ru_utime - before.ru_utime,
            "system_seconds": after.ru_stime - before.ru_stime,
            "peak_rss_bytes": after.ru_maxrss * multiplier}


def worker(script, output, profile=False):
    """Run once in a disposable child; instrumentation cannot leak to another attempt."""
    started = time.perf_counter()
    script, output = Path(script).resolve(), Path(output).resolve()
    sys.path.insert(0, str(script.parent))
    sys.argv = [str(script)]
    counts, operations, tests = Counter(), Counter(), Counter()
    result = {"schema": "forge.validation-attempt.v2", "status": "incomplete", "script": str(script)}
    profiler = cProfile.Profile() if profile else None
    code = 1
    ownership = None
    try:
        with install_worker() as ownership:
            result["test_observations"] = instrument(script.parent, operations, tests)

            def audit(event, arguments):
                if event == "subprocess.Popen":
                    counts["subprocess_launch_attempts"] += 1
                    operation = git_operation(arguments[1])
                    if operation:
                        counts["git_launch_attempts"] += 1
                        counts["git." + operation] += 1

            sys.addaudithook(audit)
            own_before = resource.getrusage(resource.RUSAGE_SELF)
            children_before = resource.getrusage(resource.RUSAGE_CHILDREN)
            suite_start = time.perf_counter()
            result["instrumentation_setup_seconds"] = suite_start - started
            if profiler:
                profiler.enable()
            try:
                runpy.run_path(str(script), run_name="__main__")
                code = 0
            except SystemExit as error:
                code = int(error.code) if isinstance(error.code, int) else (0 if error.code is None else 1)
            except BaseException as error:
                result["error"] = f"{type(error).__name__}: {error}"
                traceback.print_exc()
            finally:
                if profiler:
                    profiler.disable()
                result["suite_wall_seconds"] = time.perf_counter() - suite_start
                result["self_resources"] = usage_delta(own_before, resource.getrusage(resource.RUSAGE_SELF))
                result["children_resources"] = usage_delta(children_before, resource.getrusage(resource.RUSAGE_CHILDREN))
                if profiler:
                    profiler.dump_stats(str(output.with_suffix(".pstats")))
            if tests["run"] > 0 and tests["run"] == tests["loaded"] and not tests["skipped"]:
                result["status"] = "passed" if code == 0 and not (tests["failures"] or tests["errors"]
                                    or tests["unexpected_successes"]) else "failed"
    except BaseException as error:
        result["error"] = f"{type(error).__name__}: {error}"
        traceback.print_exc()
    cleanup = ownership.cleanup_result if ownership is not None else None
    result["cleanup"] = cleanup if isinstance(cleanup, dict) else {
        "status": "unconfirmed", "scope": "direct_children", "errors": ["worker cleanup was not observed"]}
    result.update(exit_code=code, tests=dict(tests), operations=dict(sorted(operations.items())),
                  subprocesses=dict(sorted(counts.items())), cprofile=profile,
                  resource_scope="CPU deltas cover the instrumented suite; self RSS is the whole child-process "
                                 "high-water, children RSS is the platform RUSAGE_CHILDREN maximum. "
                                 "Neither is a simultaneous process-tree peak and they must not be added.",
                  timing_scope="Test totals include their setup, body, teardown and cleanup phases. Class fixtures "
                               "are separate. Nested timings overlap and must not be added to their enclosing "
                               "measurements. Child CPU covers children reaped during each interval. Collection "
                               "covers unittest loading after instrumentation imports; instrumentation setup "
                               "and whole-process duration remain separate. Observations do not change outcomes.")
    write_json(output, result)
    if code:
        return code
    return 0 if result["status"] == "passed" and result["cleanup"]["status"] == "confirmed" else 2


def run_attempt(command, directory, timeout, *, cwd):
    """Observe one worker, then settle ownership on every exit before qualification."""
    directory.mkdir()
    result = {"status": "incomplete", "measurement_status": "incomplete", "command": command,
              "execution": {"status": "not_started"},
              "cleanup": {"status": "unconfirmed", "errors": ["no process owner was established"]},
              "watchdog_seconds": timeout,
              "started_unix_ns": time.time_ns()}
    started = time.perf_counter()
    owner = None
    interrupted = None
    with (directory / "stdout.txt").open("wb") as stdout, (directory / "stderr.txt").open("wb") as stderr:
        try:
            # Only this entry installs the creation guards and child owner.
            # Arbitrary commands are not supported profiling workers.
            if (not isinstance(command, (list, tuple)) or len(command) not in (7, 8)
                    or tuple(command[:2]) != (sys.executable, "-B")
                    or Path(command[2]).resolve() != Path(__file__).resolve()
                    or command[3] != "--worker-script" or command[5] != "--output"
                    or Path(command[6]).resolve() != (directory / "metrics.json").resolve()
                    or len(command) == 8 and command[7] != "--cprofile"):
                raise ValueError("unsupported profiling command; use this profiler's guarded worker entry")
            owner = AttemptOwner(command, cwd=cwd, stdout=stdout, stderr=stderr)
            result["execution"]["status"] = "completed" if owner.observe(timeout) else "timeout"
        except BaseException as error:
            result["execution"] = {"status": "observer_error" if owner is not None else "launch_error",
                                   "error": f"{type(error).__name__}: {error}"}
            result["error"] = result["execution"]["error"]
            if owner is None and hasattr(error, "cleanup"):
                result["cleanup"] = error.cleanup
            if not isinstance(error, Exception):
                interrupted = error
        finally:
            # A worker exit, observer exception, or timeout all require the
            # same owner retirement. Never let metrics stand in for cleanup.
            if owner is not None:
                try:
                    result["cleanup"] = owner.close()
                except BaseException as error:
                    result["cleanup"] = {"status": "failed",
                                         "errors": [f"{type(error).__name__}: {error}"]}
                    if not isinstance(error, Exception) and interrupted is None:
                        interrupted = error
                result["returncode"] = owner.process.returncode
                result["execution"]["returncode"] = owner.process.returncode
                if result["execution"]["status"] == "completed" and owner.process.returncode != 0:
                    result["execution"]["status"] = "failed"
    result["process_wall_seconds"] = time.perf_counter() - started
    metrics = directory / "metrics.json"
    if metrics.is_file():
        try:
            measured = json.loads(metrics.read_text())
            if measured.get("schema") not in {"forge.validation-attempt.v1", "forge.validation-attempt.v2"}:
                raise ValueError("unexpected attempt schema")
            if measured.get("status") not in {"passed", "failed", "incomplete"}:
                raise ValueError("missing or invalid measurement status")
            tests = measured.get("tests", {})
            if measured["status"] == "passed" and (not tests.get("run") or tests.get("run") != tests.get("loaded")
                                                    or tests.get("skipped") or tests.get("failures")
                                                    or tests.get("errors") or tests.get("unexpected_successes")):
                raise ValueError("successful measurement lacks a complete passing test inventory")
            if measured["schema"] == "forge.validation-attempt.v2":
                cleanup = measured.get("cleanup")
                if not isinstance(cleanup, dict) or cleanup.get("status") not in {"confirmed", "failed", "unconfirmed"}:
                    raise ValueError("missing or invalid worker cleanup")
            result["measurement"] = measured
            result["measurement_status"] = measured["status"]
        except (OSError, ValueError, KeyError, AttributeError) as error:
            result["metrics_error"] = "incomplete metrics: " + str(error)
            result.setdefault("error", result["metrics_error"])
    else:
        result["metrics_error"] = "missing metrics"

    execution = result["execution"]["status"]
    measured = result.get("measurement", {})
    if execution == "timeout":
        result["status"] = "timeout"
    elif result["measurement_status"] == "failed":
        result["status"] = "failed"
    elif result["measurement_status"] == "passed":
        if execution == "failed":
            result["status"] = "failed"
        elif execution == "completed" and result["cleanup"]["status"] == "confirmed" \
                and measured.get("schema") == "forge.validation-attempt.v2" \
                and measured.get("cleanup", {}).get("status") == "confirmed":
            result["status"] = "passed"
        # v1 measurements remain readable, with their original measured
        # outcome. They cannot establish the new worker cleanup requirement.
    result["logs_sha256"] = {name: digest(directory / name) for name in ("stdout.txt", "stderr.txt")}
    write_json(directory / "attempt.json", result)
    if interrupted is not None:
        raise interrupted
    return result


def measure_attempt(command, directory, timeout, *, repository, initial_identity):
    """Bind the timed attempt to fresh endpoint identities, never to setup alone."""
    result = {"status": "incomplete", "command": command, "watchdog_seconds": timeout}
    try:
        before = input_identity(repository)
        result = run_attempt(command, directory, timeout, cwd=repository)
        attempt_status = result["status"]
        result.setdefault("measurement_status", attempt_status)
        result["status"] = "incomplete"
        result["inputs_before_sha256"] = identity_digest(before)
        if before != initial_identity:
            result["inputs_before"] = before
        # Preserve an unqualified measured outcome if the after-read or its
        # publication fails. A successful child alone does not qualify a run.
        write_json(directory / "attempt.json", result)
        after = input_identity(repository)
        result["inputs_after_sha256"] = identity_digest(after)
        if before == after and before == initial_identity:
            result["status"] = attempt_status
        elif before != after:
            result["inputs_after"] = after
            result["error"] = "validation sources, evidence, Git head or profiler changed during the attempt"
        else:
            result["error"] = "validation inputs changed since the measurement plan; mixed identities are unqualified"
    except (OSError, ValueError, SyntaxError, subprocess.SubprocessError) as error:
        result["error"] = "incomplete input identity: " + str(error)
    directory.mkdir(parents=True, exist_ok=True)
    write_json(directory / "attempt.json", result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=ROOT)
    parser.add_argument("--suite", choices=SUITES, default="summary")
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--condition", default="idle requested; OS filesystem caches uncontrolled")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cprofile", action="store_true")
    parser.add_argument("--worker-script", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.worker_script:
        return worker(args.worker_script, args.output, args.cprofile)
    if os.name != "posix":
        parser.error("resource measurements require Linux or macOS")
    if args.repetitions < 1 or not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("repetitions and timeout must be positive and timeout finite")
    repository, output = args.repository.resolve(), args.output.resolve()
    if output.is_relative_to(repository / "docs/research/compilation-scalability"):
        parser.error("measurements must be written outside historical evidence")
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema": "forge.validation-profile.v2", "status": "incomplete", "attempts": [],
              "repository": str(repository), "suite": args.suite, "planned_repetitions": args.repetitions,
              "condition": args.condition, "watchdog_seconds": args.timeout, "cprofile": args.cprofile,
              "host": {"system": platform.system(), "release": platform.release(), "machine": platform.machine(),
                       "python": sys.version, "cpu_count": os.cpu_count()},
              "instrumentation": "Selected function wrappers and Python subprocess audit events. "
                                 "Counts include attempted launches. Parent identity/inventory setup is excluded. "
                                 "Optional cProfile adds overhead; compare separately from ordinary measurements.",
              "ownership_scope": "One root process group; nested workers inherit it and delegate group cleanup. "
                                 "Only the root can confirm group absence. Worker guards reject unsupported Python "
                                 "creation/detachment routes and retire tracked direct children. External commands "
                                 "must remain in the group and retire their own descendants. This is not a sandbox "
                                 "for arbitrary native payloads. v1 reports do not establish v2 cleanup qualification.",
              "identity_scope": "Input/source/profiler hashes and Git head are read before and after each attempt, "
                                "outside the timed child. Changed or unreadable endpoints, or differences from "
                                "the initial plan, leave the attempt incomplete. Endpoint equality does not prove "
                                "the absence of edits later reverted."}
    write_json(output / "report.json", report)
    setup_started = time.perf_counter()
    try:
        report["revision"] = git_identity(repository)
        report["inventory"] = inventory(repository)
        report["profiler_sha256"] = digest(__file__)
        initial_identity = {"head": report["revision"]["head"], "inventory": report["inventory"],
                            "profiler_sha256": report["profiler_sha256"]}
        report["inputs_sha256"] = identity_digest(initial_identity)
        report["setup_wall_seconds"] = time.perf_counter() - setup_started
        write_json(output / "report.json", report)
        for number in range(1, args.repetitions + 1):
            directory = output / f"attempt-{number}"
            command = [sys.executable, "-B", str(Path(__file__).resolve()), "--worker-script",
                       str(repository / DIRECTORY / SUITES[args.suite]), "--output", str(directory / "metrics.json")]
            if args.cprofile:
                command.append("--cprofile")
            result = measure_attempt(command, directory, args.timeout, repository=repository,
                                     initial_identity=initial_identity)
            result["attempt"] = number
            report["attempts"].append(result)
            write_json(output / "report.json", report)
        report["status"] = "passed" if all(item["status"] == "passed" for item in report["attempts"]) else "failed"
    except (OSError, ValueError, SyntaxError, subprocess.SubprocessError) as error:
        report["error"] = f"{type(error).__name__}: {error}"
    write_json(output / "report.json", report)
    print(f"{args.suite}: {report['status']}; {len(report['attempts'])}/{args.repetitions} attempts retained in {output}")
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
