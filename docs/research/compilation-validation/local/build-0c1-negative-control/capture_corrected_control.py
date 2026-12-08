"""Capture the registered nested-worker timeout control; this is not a benchmark.

The old and corrected drivers use different fixture adapters but examine the
same failure condition: an active nested worker must not survive its outer
attempt's timeout. The registered test and its original cleanups run unchanged.
An expected outer timeout remains a timeout in the retained attempt result.
"""

import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import traceback
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[5]
SOURCES = tuple("tests/benchmarks/compilation/" + name for name in (
    "profile_validation.py", "profile_ownership.py", "test_profile_validation.py"))
TEST = "test_profile_validation.ProfileValidationTests.test_outer_timeout_retires_an_active_nested_worker"


def identity(repository):
    def git(*arguments):
        return subprocess.run(["git", "-C", str(repository), *arguments], check=True,
                              capture_output=True, text=True, timeout=5).stdout.strip()

    return {
        "head": git("rev-parse", "--verify", "HEAD"),
        "sources_sha256": {name: hashlib.sha256((repository / name).read_bytes()).hexdigest()
                           for name in SOURCES},
        "source_worktree_status": git("status", "--porcelain", "--untracked-files=normal", "--", *SOURCES),
    }


def capture_test(report):
    tests = importlib.import_module("test_profile_validation")
    profile = tests.profile
    if tests.ownership.current_context() is not None:
        raise RuntimeError("Run this diagnostic outside a profiling worker's ownership environment")
    report["root_outside_profiling_environment"] = True
    events = report["events"]
    attempts = report["outer_attempts"]
    original_attempt = profile.run_attempt
    original_accept = tests.WorkerPipes.accept
    original_retired = tests.WorkerPipes.await_retired
    original_close = tests.WorkerPipes.close
    original_cleanups = tests.ProfileValidationTests.doCleanups
    closing = False

    def attempt(*arguments, **keywords):
        result = original_attempt(*arguments, **keywords)
        attempts.append(result)
        events.append({"event": "outer_attempt_returned", "status": result.get("status")})
        return result

    def accept(pipes, record):
        result = original_accept(pipes, record)
        events.append({"event": "nested_ready", "record": dict(record)})
        return result

    def retired(pipes):
        event = {"event": "retirement_eof", "phase": "fixture_cleanup" if closing else "test_body",
                 "record": dict(pipes.record) if pipes.record is not None else None, "success": False}
        events.append(event)
        try:
            result = original_retired(pipes)
            event["success"] = True
            return result
        except BaseException as error:
            event["error"] = f"{type(error).__name__}: {error}"
            raise

    def close(pipes):
        nonlocal closing
        closing = True
        event = {"event": "fixture_closed", "success": False}
        try:
            result = original_close(pipes)
            event["success"] = True
            return result
        except BaseException as error:
            event["error"] = f"{type(error).__name__}: {error}"
            raise
        finally:
            event["descriptors_closed"] = all(getattr(pipes, name) is None
                                              for name in ("ready", "anchor", "control"))
            events.append(event)
            closing = False

    def cleanups(case):
        event = {"event": "original_doCleanups", "returned": False}
        events.append(event)
        result = original_cleanups(case)
        event.update(returned=True, reported_success=result)
        return result

    result = unittest.TestResult()
    with mock.patch.object(profile, "run_attempt", new=attempt), \
            mock.patch.object(tests.WorkerPipes, "accept", new=accept), \
            mock.patch.object(tests.WorkerPipes, "await_retired", new=retired), \
            mock.patch.object(tests.WorkerPipes, "close", new=close), \
            mock.patch.object(tests.ProfileValidationTests, "doCleanups", new=cleanups):
        suite = unittest.defaultTestLoader.loadTestsFromName(TEST)
        report["tests_loaded"] = suite.countTestCases()
        suite.run(result)
    report["test_result"] = {
        "run": result.testsRun,
        "counts": {"run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
                   "skipped": len(result.skipped), "expected_failures": len(result.expectedFailures),
                   "unexpected_successes": len(result.unexpectedSuccesses)},
        "failures": [{"test": case.id(), "traceback": detail} for case, detail in result.failures],
        "errors": [{"test": case.id(), "traceback": detail} for case, detail in result.errors],
        "skipped": [{"test": case.id(), "reason": reason} for case, reason in result.skipped],
        "expected_failures": [{"test": case.id(), "traceback": detail}
                              for case, detail in result.expectedFailures],
        "unexpected_successes": [case.id() for case in result.unexpectedSuccesses],
        "was_successful": result.wasSuccessful(),
    }


def classify(report):
    result = report.get("test_result", {})
    complete_test = (report.get("tests_loaded") == result.get("run") == 1
                     and result.get("was_successful") is True
                     and not any(result.get(name) for name in (
                         "failures", "errors", "skipped", "expected_failures", "unexpected_successes")))
    attempts = report["outer_attempts"]
    outer = attempts[0] if len(attempts) == 1 else {}
    cleanup = outer.get("cleanup", {})
    ready = [event["record"] for event in report["events"] if event["event"] == "nested_ready"]
    retired = [event for event in report["events"] if event["event"] == "retirement_eof"]
    closed = [event for event in report["events"] if event["event"] == "fixture_closed"]
    cleanups = [event for event in report["events"] if event["event"] == "original_doCleanups"]
    facts = {
        "active_nested_worker": ready[0] if len(ready) == 1 else None,
        "nested_group_matches_owner": len(ready) == 1 and ready[0].get("group") == cleanup.get("group"),
        "nested_owner_matches_outer": len(ready) == 1 and ready[0].get("owner_id") == cleanup.get("owner_id"),
        "timeout_retained": outer.get("status") == outer.get("execution", {}).get("status") == "timeout",
        "direct_reaped": cleanup.get("direct_reaped") is True,
        "retired_eof_in_test_body": any(event["success"] and event["phase"] == "test_body" for event in retired),
        "retired_eof_in_fixture_cleanup": any(event["success"] and event["phase"] == "fixture_cleanup"
                                             for event in retired),
        "fixture_cleanup_confirmed": bool(closed) and all(event["success"] and event["descriptors_closed"]
                                                           for event in closed)
                                     and bool(cleanups) and all(event["returned"] for event in cleanups),
        "outer_cleanup_status": cleanup.get("status", "unconfirmed"),
        "outer_group_empty": cleanup.get("group_empty"),
    }
    before, after = report.get("source_before"), report.get("source_after")
    report["source_endpoints_equal"] = before is not None and before == after
    report["source_files_clean"] = before is not None and not before.get("source_worktree_status")
    report["facts"] = facts
    required = ("nested_group_matches_owner", "nested_owner_matches_outer", "timeout_retained", "direct_reaped",
                "retired_eof_in_test_body", "retired_eof_in_fixture_cleanup", "fixture_cleanup_confirmed")
    report["registered_test_passed"] = complete_test
    report["status"] = "passed" if (complete_test and all(facts[name] for name in required)
                                     and facts["outer_cleanup_status"] == "confirmed"
                                     and report["source_endpoints_equal"] and report["source_files_clean"]
                                     and not report.get("driver_errors")) else "incomplete"
    if result.get("failures") or result.get("errors") or result.get("unexpected_successes"):
        report["status"] = "failed"


def publish(path, report):
    """Publish a complete new record without overwriting an earlier observation."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, prefix=path.name + ".", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        os.link(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    repository, output = arguments.repository.resolve(), arguments.output.resolve()
    if output.exists():
        parser.error("--output already exists; use a new path to preserve prior observations")
    report = {
        "schema": "forge.build0c1.corrected-control.v1", "status": "incomplete", "test": TEST,
        "scope": "Diagnostic execution of one registered correctness control; not a performance comparison.",
        "comparison": "Old and corrected fixture adapters differ; both inspect active nested-worker survival "
                      "after an outer execution timeout. Old evidence remains unchanged.",
        "classification": "A passed diagnostic requires the registered test, captured retirement/cleanup facts "
                          "and unchanged clean source endpoints. The retained outer attempt remains a timeout; "
                          "this is not a successful profiling measurement or a full-suite/native qualification.",
        "identity_limit": "Equal endpoint identities do not rule out intermediate edits that were later reverted.",
        "repository": str(repository), "driver_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "host": {"system": platform.system(), "machine": platform.machine(), "python": sys.version},
        "events": [], "outer_attempts": [], "driver_errors": [],
        "root_outside_profiling_environment": False,
    }
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(repository / "tests/benchmarks/compilation"))
    try:
        report["source_before"] = identity(repository)
        capture_test(report)
    except Exception:
        report["driver_errors"].append(traceback.format_exc())
    finally:
        try:
            report["source_after"] = identity(repository)
        except Exception:
            report["driver_errors"].append(traceback.format_exc())
    classify(report)
    publish(output, report)
    print(json.dumps({"status": report["status"], "output": str(output), "facts": report["facts"]}, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
