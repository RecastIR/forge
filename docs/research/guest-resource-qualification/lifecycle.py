#!/usr/bin/env python3
"""Capture/check the independent IO.1a.1 lifecycle model on Linux.

This is a language-level ownership model, not a Windows or Darwin API observation.
Capture preserves raw commands on failure. Historical checks read committed producers;
applicability compares only their recorded source identities. Exit 2 means missing
evidence/history; exit 1 means contradiction or failed requested qualification.
"""

import argparse
import ast
import copy
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
from evidence_revisions import (APPLICABILITY_SCOPE, History, MissingEvidence,  # noqa: E402
                                Observation, compare, require_commit, sha256)

SCHEMA = "forge.guest-resource-lifecycle.v1"
BASELINE = "ef6d7d05827c402c8f3d281df5b24575ee06d2f6"
PREFIX = "docs/research/guest-resource-qualification"
FILES = (f"{PREFIX}/lifecycle.cpp", f"{PREFIX}/lifecycle.py", "docs/research/evidence_revisions.py")
SCOPE = "Independent candidate lifecycle mechanics; not Forge execution or native API race behavior"
BOOLEAN_FACTS = ("published", "rejected", "cleanup_deferred", "storage_alive_after_cleanup",
                 "unsafe_publication_observed", "second_settlement_rejected")

# Trace columns: event, live handles, pending acquisitions, semantic retirement.
# These expectations express the candidate contract independently of passed flags.
EXPECTED = {
    "lifecycle-duplicate-before-cleanup": {
        "id": "IO-L01", "flags": [True, False, False, False, False, True],
        "trace": [["create", 1, 0, False], ["reserve", 1, 1, False],
                  ["publish", 2, 1, False], ["commit", 2, 0, False],
                  ["close-source", 1, 0, False], ["close-target", 0, 0, False],
                  ["cleanup", 0, 0, True], ["destroy", 0, 0, True]]},
    "lifecycle-failed-publication-source-live": {
        "id": "IO-L02", "flags": [False, True, False, False, False, True],
        "trace": [["create", 1, 0, False], ["reserve", 1, 1, False],
                  ["reject-publication", 1, 1, False], ["rollback", 1, 0, False],
                  ["close-source", 0, 0, False], ["cleanup", 0, 0, True],
                  ["destroy", 0, 0, True]]},
    "lifecycle-close-during-admitted-duplicate": {
        "id": "IO-L03", "flags": [True, False, True, False, False, True],
        "trace": [["create", 1, 0, False], ["reserve", 1, 1, False],
                  ["close-source", 0, 1, False], ["publish", 1, 1, False],
                  ["commit", 1, 0, False], ["close-target", 0, 0, False],
                  ["cleanup", 0, 0, True], ["destroy", 0, 0, True]]},
    "lifecycle-failed-publication-source-closed": {
        "id": "IO-L04", "flags": [False, True, True, False, False, True],
        "trace": [["create", 1, 0, False], ["reserve", 1, 1, False],
                  ["close-source", 0, 1, False], ["reject-publication", 0, 1, False],
                  ["rollback", 0, 0, False], ["cleanup", 0, 0, True],
                  ["destroy", 0, 0, True]]},
    "lifecycle-storage-without-authority": {
        "id": "IO-L05", "flags": [False, True, False, True, False, False],
        "trace": [["create", 1, 0, False], ["retain-storage", 1, 0, False],
                  ["close-source", 0, 0, False], ["cleanup", 0, 0, True],
                  ["reject-no-reservation", 0, 0, True], ["destroy", 0, 0, True]]},
    "lifecycle-storage-only-negative-control": {
        "id": "IO-L06", "flags": [True, False, False, True, True, False],
        "trace": [["create", 1, 0, False], ["retain-storage", 1, 0, False],
                  ["close-source", 0, 0, False], ["cleanup", 0, 0, True],
                  ["unsafe-publish", 1, 0, True], ["close-target", 0, 0, True],
                  ["destroy", 0, 0, True]]},
    "lifecycle-abandoned-reservation": {
        "id": "IO-L07", "flags": [False, False, True, False, False, True],
        "trace": [["create", 1, 0, False], ["reserve", 1, 1, False],
                  ["close-source", 0, 1, False], ["rollback", 0, 0, False],
                  ["cleanup", 0, 0, True], ["destroy", 0, 0, True]]},
    "lifecycle-target-retirement-rejects-publication": {
        "id": "IO-L08", "flags": [False, True, True, False, False, True],
        "trace": [["create", 1, 0, False], ["reserve", 1, 1, False],
                  ["stop-admission", 1, 1, False], ["close-source", 0, 1, False],
                  ["reject-target-retired", 0, 1, False], ["rollback", 0, 0, False],
                  ["cleanup", 0, 0, True], ["destroy", 0, 0, True]]},
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def parse(raw):
    def invalid(value):
        raise ValueError(f"non-JSON numeric constant: {value}")
    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid)


def same(left, right):
    # JSON representation preserves bool/integer/float distinctions that == does not.
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def historical_spec(raw):
    result = {}
    for node in ast.parse(raw).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in {"SCHEMA", "BASELINE", "BOOLEAN_FACTS", "EXPECTED"}:
                require(name not in result, f"duplicate historical model declaration: {name}")
                result[name] = ast.literal_eval(node.value)
    require(set(result) == {"SCHEMA", "BASELINE", "BOOLEAN_FACTS", "EXPECTED"}, "missing model declarations")
    require(result["SCHEMA"] == SCHEMA and result["BASELINE"] == BASELINE and
            result["BOOLEAN_FACTS"] == BOOLEAN_FACTS, "unsupported historical lifecycle contract")
    return result["EXPECTED"]


def observations(raw, expected):
    rows = [parse(line) for line in raw.splitlines() if line.strip()]
    require(all(isinstance(row, dict) for row in rows), "lifecycle rows must be objects")
    require([row.get("name") for row in rows] == list(expected), "missing, extra, duplicated or reordered lifecycle rows")
    for row in rows:
        contract = expected[row["name"]]
        facts = dict(zip(BOOLEAN_FACTS, contract["flags"]))
        facts.update(cleanup_count=1, destruction_count=1, weak_expired=True)
        wanted = {"id": contract["id"], "name": row["name"], "passed": True,
                  "facts": facts, "trace": contract["trace"]}
        require(same(row, wanted), f"lifecycle facts or event trace violate contract: {row['name']}")
    return rows


def compile_command(compiler, root, output, profile):
    flags = ["-std=c++20", "-Wall", "-Wextra", "-Werror", "-Wconversion", "-g", "-pthread"]
    flags += (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
              if profile == "sanitize" else ["-O2"])
    return [compiler, *flags, str(root / PREFIX / "lifecycle.cpp"), "-o", str(output / "lifecycle")]


def capture(args):
    output = args.output.resolve()
    require(not output.exists(), "capture directory must be new; retained receipts are never overwritten")
    output.mkdir(parents=True)
    receipt = {"schema": SCHEMA, "baseline": BASELINE, "scope": SCOPE, "profile": args.profile,
               "status": "incomplete", "expected_source_revision": args.expected_revision,
               "started_utc": datetime.now(timezone.utc).isoformat(), "commands": [], "observations": [],
               "source_root": str(ROOT), "output_directory": str(output),
               "host": {"system": platform.system(), "release": platform.release(),
                        "version": platform.version(), "machine": platform.machine(),
                        "python": platform.python_version(), "pointer_bytes": struct.calcsize("P")}}

    def run(label, argv, cwd, timeout, environment):
        receipt["failure_stage"] = label
        row = {"label": label, "argv": argv, "cwd": str(cwd), "timeout_seconds": timeout,
               "environment": environment}
        receipt["commands"].append(row)
        start = time.monotonic()
        try:
            result = subprocess.run(argv, cwd=cwd, env={**os.environ, **environment}, capture_output=True,
                                    text=True, timeout=timeout)
            row.update(exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr)
            require(result.returncode == 0, f"{label} failed with exit {result.returncode}")
            return result.stdout
        except subprocess.TimeoutExpired as error:
            row.update(exit_code=None, timed_out=True,
                       stdout=(error.stdout or b"").decode(errors="replace"),
                       stderr=(error.stderr or b"").decode(errors="replace"))
            raise
        finally:
            row["elapsed_seconds"] = time.monotonic() - start

    try:
        receipt["failure_stage"] = "preflight"
        require(platform.system() == "Linux" and struct.calcsize("P") == 8, "this independent capture profile is Linux 64-bit only")
        history = History(ROOT)
        revision = history.commit("HEAD")
        receipt["source_revision"] = revision
        require(revision == require_commit(args.expected_revision, "requested revision"), "HEAD differs from requested revision")
        require(history.is_ancestor(BASELINE, revision), "model source does not descend from IO.1a baseline")
        sources = {name: sha256((ROOT / name).read_bytes()) for name in FILES}
        receipt["source_files"] = sources
        dirty = [name for name, value in sources.items()
                 if history.object_id(revision, name) is None or sha256(history.read(revision, name)) != value]
        receipt.update(committed_source=not dirty, dirty_source_files=dirty)
        require(not dirty or args.allow_dirty, "commit model producers before qualification")
        compiler = shutil.which(args.cxx)
        require(compiler and Path(compiler).is_absolute(), "C++ compiler is unavailable")
        options = {}
        if args.profile == "sanitize":
            asan = os.environ.get("ASAN_OPTIONS", "")
            require(asan in {"", "detect_leaks=0"}, "unsupported ASan option override")
            require(not os.environ.get("LSAN_OPTIONS"), "unsupported LSan option override")
            options = {"ASAN_OPTIONS": asan, "LSAN_OPTIONS": "",
                       "UBSAN_OPTIONS": "halt_on_error=1:print_stacktrace=1"}
        receipt["sanitizer_options"] = options
        receipt["instrumented_scope"] = "standalone lifecycle.cpp only" if options else "none"
        receipt["leak_sanitizer_disabled"] = options.get("ASAN_OPTIONS") == "detect_leaks=0"
        run("compiler", [compiler, "--version"], ROOT, 30, {})
        run("compile", compile_command(compiler, ROOT, output, args.profile), output, 120, {})
        binary = output / "lifecycle"
        receipt["binary"] = {"sha256": sha256(binary.read_bytes()), "bytes": binary.stat().st_size}
        raw = run("execute", [str(binary)], output, 30, options)
        receipt["failure_stage"] = "semantics"
        receipt["observations"] = observations(raw, EXPECTED)
        require(history.commit("HEAD") == revision and
                all(sha256((ROOT / name).read_bytes()) == value for name, value in sources.items()),
                "producer changed during capture")
        receipt["status"] = "development" if dirty else "passed"
        receipt.pop("failure_stage")
    except Exception as error:
        receipt.update(status="failed", error=f"{type(error).__name__}: {error}")
    finally:
        receipt["finished_utc"] = datetime.now(timezone.utc).isoformat()
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": receipt["status"], "receipt": str(output / "receipt.json")}, indent=2))
    return 0 if receipt["status"] in {"passed", "development"} else 1


def load(directory, name):
    path = PurePosixPath(name)
    require(not path.is_absolute() and ".." not in path.parts and "\\" not in name, "invalid evidence path")
    result = (directory / path).resolve()
    require(result.is_relative_to(directory.resolve()), "evidence path escapes directory")
    if not result.is_file():
        raise MissingEvidence(f"missing retained evidence: {name}")
    return result.read_bytes()


def check_receipt(entry, raw, history):
    require(sha256(raw) == entry["receipt_sha256"], "retained lifecycle receipt digest mismatch")
    receipt = parse(raw)
    require(isinstance(receipt, dict), "lifecycle receipt must be an object")
    require(receipt.get("schema") == SCHEMA and receipt.get("baseline") == BASELINE and
            receipt.get("scope") == SCOPE, "wrong lifecycle receipt contract")
    if receipt.get("status") == "incomplete":
        raise MissingEvidence("lifecycle capture did not finish")
    require(receipt.get("status") == entry["outcome"] and entry["outcome"] in {"passed", "failed"},
            "ledger outcome differs or is not a committed observation")
    revision = require_commit(entry["source_revision"], "lifecycle source revision")
    require(receipt.get("source_revision") == revision == receipt.get("expected_source_revision") and
            history.is_ancestor(BASELINE, revision), "lifecycle producer revision differs")
    if receipt.get("committed_source") is not True or receipt.get("dirty_source_files") != []:
        raise MissingEvidence("capture has no exact committed lifecycle producer")
    sources = receipt.get("source_files", {})
    require(set(sources) == set(FILES), "lifecycle source scope differs")
    for name, value in sources.items():
        require(value == sha256(history.read(revision, name)), f"producer digest differs: {name}")
    expected = historical_spec(history.read(revision, f"{PREFIX}/lifecycle.py"))
    profile = receipt.get("profile")
    require(profile == entry["profile"] and profile in {"release", "sanitize"}, "unknown or mismatched lifecycle profile")
    host = receipt.get("host", {})
    require(isinstance(host, dict), "model host identity must be an object")
    require(host.get("system") == "Linux" and host.get("pointer_bytes") == 8 and
            all(isinstance(host.get(key), str) and host[key] for key in ("machine", "release", "version", "python")),
            "incomplete Linux model host identity")
    root = PurePosixPath(receipt["source_root"])
    output = PurePosixPath(receipt["output_directory"])
    require(root.is_absolute() and output.is_absolute(), "model source/build directories must be absolute")
    options = receipt.get("sanitizer_options", {})
    if profile == "sanitize":
        require(set(options) == {"ASAN_OPTIONS", "LSAN_OPTIONS", "UBSAN_OPTIONS"} and
                options["ASAN_OPTIONS"] in {"", "detect_leaks=0"} and options["LSAN_OPTIONS"] == "" and
                options["UBSAN_OPTIONS"] == "halt_on_error=1:print_stacktrace=1" and
                receipt.get("instrumented_scope") == "standalone lifecycle.cpp only",
                "unsupported instrumentation or sanitizer options")
    else:
        require(options == {} and receipt.get("instrumented_scope") == "none", "release profile claims instrumentation")
    require(receipt.get("leak_sanitizer_disabled") is (options.get("ASAN_OPTIONS") == "detect_leaks=0"),
            "leak-sanitizer scope differs from recorded options")
    commands = receipt.get("commands", [])
    require(isinstance(commands, list) and all(isinstance(row, dict) for row in commands),
            "lifecycle commands must be an object array")
    labels = [row.get("label") for row in commands]
    require(labels == ["compiler", "compile", "execute"][:len(labels)], "unexpected lifecycle command inventory")
    passed = receipt["status"] == "passed"
    if passed:
        require(len(commands) == 3, "passing lifecycle receipt lacks execution")
    observed = []
    if commands:
        compiler = commands[0]["argv"][0]
        require(PurePosixPath(compiler).is_absolute(), "compiler identity is not absolute")
        contracts = [([compiler, "--version"], str(root), 30, {}),
                     (compile_command(compiler, root, output, profile), str(output), 120, {}),
                     ([str(output / "lifecycle")], str(output), 30, options)]
        for index, row in enumerate(commands):
            actual = (row.get("argv"), row.get("cwd"), row.get("timeout_seconds"), row.get("environment"))
            require(same(actual, contracts[index]), f"command differs from exact lifecycle producer: {row['label']}")
            duration = row.get("elapsed_seconds")
            require(type(duration) in {int, float} and math.isfinite(duration) and duration >= 0 and
                    isinstance(row.get("stdout"), str) and isinstance(row.get("stderr"), str), "invalid raw command record")
            ok = type(row.get("exit_code")) is int and row["exit_code"] == 0 and not row.get("timed_out")
            require(ok or (not passed and index == len(commands) - 1), "command failed before reported continuation/success")
            if row["label"] == "execute" and ok:
                try:
                    observed = observations(row["stdout"], expected)
                except ValueError:
                    require(not passed and receipt.get("failure_stage") == "semantics", "successful claim violates lifecycle semantics")
    require(same(receipt.get("observations", []), observed), "raw and normalized lifecycle observations differ")
    if passed:
        binary = receipt.get("binary", {})
        require(isinstance(binary.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", binary["sha256"]) and
                type(binary.get("bytes")) is int and binary["bytes"] > 0, "missing model binary identity")
    else:
        require(isinstance(receipt.get("error"), str) and receipt["error"], "failed model capture lacks reason")
    result = {"name": entry["name"], "source_revision": revision, "profile": profile,
              "observed_outcome": receipt["status"], "qualified_at_recorded_revision": passed,
              "scope": SCOPE, "leak_sanitizer_disabled": receipt["leak_sanitizer_disabled"]}
    return result, Observation(entry["name"], revision, sources)


def self_check(entry, raw, history):
    original = parse(raw)

    def alter_rows(item, change):
        command = next(row for row in item["commands"] if row["label"] == "execute")
        rows = [parse(line) for line in command["stdout"].splitlines() if line.strip()]
        change(rows)
        command["stdout"] = "\n".join(json.dumps(row) for row in rows) + "\n"
        item["observations"] = rows

    def move_publication(rows):
        trace = rows[0]["trace"]
        event = trace.pop(2)
        trace.insert(len(trace) - 1, event)

    controls = {
        "changed-source": lambda item: item["source_files"].update({FILES[0]: "0" * 64}),
        "wrong-requested-revision": lambda item: item.update(expected_source_revision="0" * 40),
        "compiler-disconnected": lambda item: item["commands"][1]["argv"].__setitem__(0, "/unrecorded/compiler"),
        "overriding-compile-flag": lambda item: item["commands"][1]["argv"].append("-fno-sanitize=all"),
        "failed-execution": lambda item: item["commands"][-1].update(exit_code=1),
        "missing-observation": lambda item: alter_rows(item, lambda rows: rows.pop()),
        "false-cleanup-count": lambda item: alter_rows(item, lambda rows: rows[0]["facts"].update(cleanup_count=2)),
        "boolean-for-integer": lambda item: alter_rows(item, lambda rows: rows[0]["facts"].update(cleanup_count=True)),
        "publication-after-cleanup": lambda item: alter_rows(item, move_publication),
        "negative-control-not-exposed": lambda item: alter_rows(item, lambda rows: rows[5]["facts"].update(unsafe_publication_observed=False)),
    }
    detected = []
    for name, change in controls.items():
        altered = copy.deepcopy(original)
        change(altered)
        changed_raw = json.dumps(altered).encode()
        try:
            check_receipt({**entry, "receipt_sha256": sha256(changed_raw)}, changed_raw, history)
        except ValueError:
            detected.append(name)
        else:
            raise ValueError(f"lifecycle corruption falsely passed: {name}")
    return detected


def validate(args):
    directory = args.directory.resolve()
    ledger = parse(load(directory, "lifecycle-captures.json"))
    require(isinstance(ledger, dict), "lifecycle ledger must be an object")
    require(ledger.get("schema") == "forge.guest-resource-lifecycle-captures.v1" and
            ledger.get("baseline") == BASELINE, "unknown lifecycle ledger")
    entries = ledger.get("captures", [])
    require(isinstance(entries, list) and all(isinstance(entry, dict) and
            isinstance(entry.get("name"), str) and entry["name"] for entry in entries),
            "lifecycle captures must be named objects")
    if not entries:
        raise MissingEvidence("no retained lifecycle captures")
    require(len({entry["name"] for entry in entries}) == len(entries), "duplicate lifecycle capture names")
    history = History(args.history)
    results, applicability, checks = [], [], []
    for entry in entries:
        raw = load(directory, entry["receipt"])
        result, observation = check_receipt(entry, raw, history)
        results.append(result)
        if args.operation == "applicability":
            applicability.append(compare(history, observation, args.revision))
        if args.self_check and result["qualified_at_recorded_revision"]:
            checks.append({"capture": entry["name"], "detected": self_check(entry, raw, history)})
    if args.require_profiles:
        require({row["profile"] for row in results if row["qualified_at_recorded_revision"]} == {"release", "sanitize"},
                "both committed lifecycle profiles must qualify")
    if args.self_check and not checks:
        raise MissingEvidence("lifecycle self-check requires a passing capture")
    report = {"status": "passed", "operation": args.operation, "captures": results}
    if args.self_check:
        report["self_checks"] = checks
    if args.operation == "applicability":
        report.update(applicability=applicability, scope=APPLICABILITY_SCOPE)
        if any(row["status"] == "unknown" for row in applicability):
            report["status"] = "incomplete"
    print(json.dumps(report, indent=2, sort_keys=True))
    return 2 if report["status"] == "incomplete" else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    producer = sub.add_parser("capture")
    producer.add_argument("--profile", choices=("release", "sanitize"), required=True)
    producer.add_argument("--expected-revision", required=True)
    producer.add_argument("--output", type=Path, required=True)
    producer.add_argument("--cxx", default="c++")
    producer.add_argument("--allow-dirty", action="store_true", help="development only; never historical qualification")
    for name in ("historical", "applicability"):
        checker = sub.add_parser(name)
        checker.add_argument("--directory", type=Path, default=HERE)
        checker.add_argument("--history", type=Path, default=ROOT)
        checker.add_argument("--revision", default="HEAD")
        checker.add_argument("--self-check", action="store_true")
        checker.add_argument("--require-profiles", action="store_true")
    args = parser.parse_args()
    try:
        return capture(args) if args.operation == "capture" else validate(args)
    except MissingEvidence as error:
        print(json.dumps({"status": "incomplete", "error": str(error)}))
        return 2
    except (ValueError, KeyError, TypeError, IndexError, OSError) as error:
        print(json.dumps({"status": "failed", "error": f"{type(error).__name__}: {error}"}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
