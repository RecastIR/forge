#!/usr/bin/env python3
"""Validate a selected PATCH.1 capture without executing historical producers.

The caller selects exact producer and reviewed capture commits. Their committed
objects, not current source or identities chosen by a receipt, bind the record.
This establishes retained integrity and recorded model outcomes, not execution
attestation, native qualification or semantic equivalence of current source.
"""

import argparse
import ast
import json
from pathlib import Path
import re
import stat
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from historical_history import AvailableHistory, ApplicabilityHistory  # noqa: E402
from evidence_revisions import (  # noqa: E402
    APPLICABILITY_SCOPE, MissingEvidence, Observation, compare, require_commit, sha256,
)

BASELINE = "9860bc2bac5a7536ffa863abd8b00b4685ccf24b"
PREFIX = "docs/research/binary-modification/patch1"
SHARED_SOURCES = {
    "docs/binary-transformation.md", "docs/research/evidence_revisions.py",
    "docs/research/binary-modification/historical_history.py",
    PREFIX + "/inventory-v1.json",
}
REQUIRED_SOURCES = {
    "main.go", "identity.go", "fixture.go", "plan.go", "experiments.go",
    "model_test.go", "qualification.go", "qualification_test.go",
    "verify_history.py", "test_history.py",
}
LANES = {
    "forge-original", "forge-derived", "windows-reference", "darwin-original",
    "darwin-derived", "publication-failure", "sealed-code",
}
REQUIRED_COMMANDS = {"go-test", "go-vet", "go-build", "gofmt", "model", "history-tests"}
MAX_FILE_BYTES = 16 << 20


def relative(value):
    if not isinstance(value, str) or not value or value.startswith("/") or "\\" in value:
        raise ValueError(f"invalid relative path: {value!r}")
    if any(part in ("", ".", "..") for part in value.split("/")):
        raise ValueError(f"unsafe relative path: {value!r}")
    return value


def identity(raw):
    return {"sha256": sha256(raw), "length": len(raw)}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON member: {key}")
        result[key] = value
    return result


def document(raw):
    return json.loads(raw, object_pairs_hook=unique_object)


def files_at(history, revision, directory, exclude_evidence=False):
    oid = history.object_id(revision, directory)
    if oid is None:
        raise MissingEvidence(f"required historical directory absent: {directory}")
    found = {}

    def walk(tree, prefix):
        history.present(tree, "tree")
        for entry in history._git("ls-tree", "-z", tree).stdout.split(b"\0"):
            if not entry:
                continue
            metadata, raw_name = entry.split(b"\t", 1)
            mode, kind, member = metadata.decode().split()
            name = relative(raw_name.decode())
            path = f"{prefix}/{name}"
            if exclude_evidence and path == f"{directory}/evidence":
                continue
            if kind == "tree":
                walk(member, path)
            elif kind == "blob" and mode in ("100644", "100755"):
                history.present(member, "blob")
                found[path] = member
            else:
                raise ValueError(f"nonregular historical member: {path}")

    walk(oid, directory)
    return found


def disk_files(root, directory):
    base = root
    for part in relative(directory).split("/"):
        base /= part
        if base.is_symlink():
            raise ValueError(f"symlink evidence path: {base}")
    if not base.is_dir():
        raise MissingEvidence(f"evidence directory absent: {base}")
    found, directories = {}, set()
    for path in base.rglob("*"):
        mode = path.lstat().st_mode
        name = path.relative_to(root).as_posix()
        if stat.S_ISDIR(mode):
            directories.add(name)
        elif stat.S_ISREG(mode):
            if path.stat().st_size > MAX_FILE_BYTES:
                raise ValueError(f"evidence file exceeds bound: {name}")
            found[name] = path
        else:
            raise ValueError(f"nonregular evidence member: {name}")
        if len(found) + len(directories) > 256:
            raise ValueError("evidence inventory exceeds bound")
    expected_directories = {str(Path(name).parent) for name in found}
    for directory_name in list(expected_directories):
        expected_directories.update(str(parent) for parent in Path(directory_name).parents)
    if directories - expected_directories:
        raise ValueError("undeclared empty evidence directory")
    return found


def require_inventory(expected, actual, label):
    if set(actual) - set(expected):
        raise ValueError(f"unexpected {label}: {sorted(set(actual) - set(expected))}")
    if set(expected) - set(actual):
        raise MissingEvidence(f"missing {label}: {sorted(set(expected) - set(actual))}")


def validate_model_records(record, artifacts, source_bytes):
    commands = record["commands"]
    by_id = {command["id"]: command for command in commands}
    if len(by_id) != len(commands):
        raise ValueError("duplicate command inventory")
    if not REQUIRED_COMMANDS <= by_id.keys():
        raise MissingEvidence("required command record is absent")
    output_names = []
    for name, command in by_id.items():
        if (not command["argv"] or not all(isinstance(arg, str) for arg in command["argv"])
                or not isinstance(command["cwd"], str) or type(command["exit_code"]) is not int):
            raise ValueError(f"malformed recorded command: {name}")
        if command["stdout"] not in artifacts or command["stderr"] not in artifacts:
            raise MissingEvidence(f"recorded command output missing: {name}")
        if name in REQUIRED_COMMANDS and command["exit_code"] != 0:
            raise ValueError(f"required command did not complete successfully: {name}")
        output_names.extend((command["stdout"], command["stderr"]))
    if len(output_names) != len(set(output_names)):
        raise ValueError("recorded commands share output artifact names")
    for name, arguments in (("go-test", ["test", "-count=1", "-json", "."]), ("go-vet", ["vet", "."])):
        if by_id[name]["argv"][1:] != arguments:
            raise ValueError(f"recorded command selection mismatch: {name}")
    build, model = by_id["go-build"]["argv"], by_id["model"]["argv"]
    if len(build) != 5 or build[1:3] != ["build", "-o"] or build[4] != "." or model != [build[3]]:
        raise ValueError("recorded build/model executable relationship mismatch")
    source_names = {Path(path).name for path in source_bytes if path.endswith(".go")}
    formatting = by_id["gofmt"]["argv"][1:]
    if (not formatting or formatting[0] != "-l" or len(formatting[1:]) != len(source_names)
            or {Path(name).name for name in formatting[1:]} != source_names):
        raise ValueError("gofmt did not select every producer Go source")
    if by_id["history-tests"]["argv"][1:] != ["-B", "test_history.py"]:
        raise ValueError("history-tests command did not select the complete suite")
    directories = {by_id[name]["cwd"] for name in REQUIRED_COMMANDS}
    if len(directories) != 1 or not next(iter(directories)).endswith("/" + PREFIX):
        raise ValueError("required commands disagree on the producer package directory")
    directory = next(iter(directories))
    if any(name not in (Path(name).name, directory + "/" + Path(name).name) for name in formatting[1:]):
        raise ValueError("gofmt selected a source outside the producer package")
    if by_id["model"]["stdout"] != "report.json" or by_id["go-test"]["stdout"] != "go-test.jsonl":
        raise ValueError("model/test command output binding mismatch")
    if artifacts[by_id["gofmt"]["stdout"]].strip():
        raise ValueError("recorded gofmt check found unformatted files")
    syntax = ast.parse(source_bytes[PREFIX + "/test_history.py"])
    history_count = sum(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_")
                        for cls in syntax.body if isinstance(cls, ast.ClassDef) and cls.name == "HistoricalCaptureTests"
                        for node in cls.body)
    history_output = artifacts[by_id["history-tests"]["stdout"]] + artifacts[by_id["history-tests"]["stderr"]]
    completion = re.search(rb"(?m)^Ran (\d+) tests? in [0-9.]+s$", history_output)
    if history_count == 0 or completion is None or int(completion[1]) != history_count or not history_output.rstrip().endswith(b"\nOK"):
        raise ValueError("history-tests output lacks complete successful unittest execution")
    inventory = document(source_bytes[PREFIX + "/inventory-v1.json"])
    if inventory.get("schema") != "PATCH.1/case-inventory-v1":
        raise ValueError("unsupported historical case inventory")
    report = document(artifacts["report.json"])
    wanted = {"schema": "PATCH.1/observations-v1", "baseline": BASELINE,
              "contract": "PATCH.1/model-v1", "identity_version": "PATCH.1/identity-v1",
              "qualification_contract": "PATCH.1/qualification-model-v1",
              "profile": "synthetic-pe32plus-amd64-mov32-v1", "guest": "windows-amd64-pe32plus"}
    if any(report.get(key) != value for key, value in wanted.items()) or report.get("all_model_expectations_met") is not True:
        raise ValueError("model report contract or outcome mismatch")
    required_tests = set()
    for key, parent, passed, expected, actual in (
        ("core_cases", "TestCoreE1ThroughE5", "passed", "expected", "actual"),
        ("qualification_cases", "TestQualificationFiniteInventory", "meets_expectation", "expected_assessment", "actual_assessment"),
    ):
        rows = report[key]
        names = [row["case"] for row in rows]
        if not names or len(names) != len(set(names)):
            raise ValueError("empty or duplicate model case inventory")
        if {row["case"]: row[expected] for row in rows} != inventory[key]:
            raise ValueError("report differs from independently selected case inventory")
        for row in rows:
            if row[passed] is not True or row[expected] != row[actual]:
                raise ValueError(f"recorded model mismatch: {row['case']}")
            required_tests.add(parent + "/" + row["case"])
    started, passed_tests, package_passes = set(), set(), 0
    for line in artifacts["go-test.jsonl"].splitlines():
        event = document(line)
        action, test = event.get("Action"), event.get("Test")
        if action in ("fail", "skip"):
            raise ValueError(f"failed or skipped recorded Go test: {test}")
        if test and action == "run":
            if test in started:
                raise ValueError(f"duplicate recorded Go test: {test}")
            started.add(test)
        if action == "pass":
            if test:
                if test not in started or test in passed_tests:
                    raise ValueError(f"unstarted or duplicated Go test pass: {test}")
                passed_tests.add(test)
            else:
                package_passes += 1
    observed_cases = {name for name in passed_tests if name.startswith(("TestCoreE1ThroughE5/", "TestQualificationFiniteInventory/"))}
    expected_top = set()
    for path, raw_source in source_bytes.items():
        if path.endswith("_test.go"):
            expected_top.update(name.decode() for name in re.findall(rb"(?m)^func (Test[A-Za-z0-9_]+)\(t \*testing\.T\) \{", raw_source))
    observed_top = {name for name in passed_tests if "/" not in name}
    if package_passes != 1 or started != passed_tests or observed_cases != required_tests or not expected_top or observed_top != expected_top:
        raise ValueError("incomplete test execution or report/test case inventory disagreement")
    lanes = report["unexecuted_lanes"]
    if (record["lanes"] != lanes or len(lanes) != len(LANES)
            or {lane["id"] for lane in lanes} != LANES
            or any(lane["status"] != "not-executed" or not lane["reason"] for lane in lanes)
            or not report["limitations"] or not record["limitations"] or not record["host"]):
        raise ValueError("integration disposition or limitations were lost")
    return {"recorded_go_tests": len(passed_tests), "recorded_model_cases": len(required_tests)}


def verify(history_root, producer, capture, evidence, applicability=None):
    for name, value in (("producer", producer), ("capture", capture)):
        require_commit(value, name)
    relative(evidence)
    if not evidence.startswith(PREFIX + "/evidence/"):
        raise ValueError("capture must be below the PATCH.1 evidence directory")
    history = AvailableHistory(history_root)
    for revision in (BASELINE, producer, capture):
        history.present(revision, "commit")
    if not history.is_ancestor(BASELINE, producer) or not history.is_ancestor(producer, capture):
        raise ValueError("selected baseline, producer and capture ancestry mismatch")
    committed = files_at(history, capture, evidence)
    disk = disk_files(history.repository, evidence)
    require_inventory(committed, disk, "capture files")
    raw = {}
    for name, path in disk.items():
        data = path.read_bytes()
        if data != history.read(capture, name):
            raise ValueError(f"capture bytes differ from selected reviewed commit: {name}")
        raw[name[len(evidence) + 1:]] = data
    if "validation.json" not in raw:
        raise MissingEvidence("validation.json is absent from the selected capture")
    record = document(raw.pop("validation.json"))
    if record.get("schema") != "PATCH.1/evidence-v1" or record.get("baseline") != BASELINE or record.get("producer") != producer:
        raise ValueError("receipt disagrees with independently selected authority")
    scoped = files_at(history, producer, PREFIX, exclude_evidence=True)
    sources = {path for path in scoped if Path(path).suffix in (".go", ".py")} | SHARED_SOURCES
    if not {PREFIX + "/" + name for name in REQUIRED_SOURCES} <= sources:
        raise MissingEvidence("selected producer lacks required PATCH.1 sources")
    require_inventory(sources, record["producer_files"], "producer sources")
    source_bytes = {}
    for path in sources:
        if history.object_id(producer, path) is None:
            raise MissingEvidence(f"required historical source absent: {path}")
        source_bytes[path] = history.read(producer, path)
        expected = identity(source_bytes[path])
        if record["producer_files"][path] != expected or type(record["producer_files"][path].get("length")) is not int:
            raise ValueError(f"producer identity mismatch: {path}")
    require_inventory(raw, record["artifacts"], "artifact records")
    for name, data in raw.items():
        if record["artifacts"][name] != identity(data) or type(record["artifacts"][name].get("length")) is not int:
            raise ValueError(f"artifact identity mismatch: {name}")
    outcomes = validate_model_records(record, raw, source_bytes)
    observation = Observation("PATCH.1 selected historical producer", producer,
                              files={path: record["producer_files"][path]["sha256"] for path in sources})
    current = ({"status": "unknown", "reason": "No optional applicability revision selected."}
               if applicability is None else compare(ApplicabilityHistory(history.repository), observation, applicability))
    return {"status": "valid", "baseline": BASELINE, "producer": producer, "capture": capture,
            "evidence": evidence, "outcomes": outcomes,
            "applicability": {**current, "scope": APPLICABILITY_SCOPE},
            "scope": "Retained source/capture integrity and recorded model outcomes only; no historical producer execution or native qualification."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", required=True)
    parser.add_argument("--producer", required=True)
    parser.add_argument("--capture", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--applicability")
    args = parser.parse_args(argv)
    try:
        result = verify(args.history, args.producer, args.capture, args.evidence, args.applicability)
        status = 0
    except (MissingEvidence, OSError) as error:
        result, status = {"status": "incomplete", "diagnostic": str(error)}, 2
    except (ValueError, KeyError, TypeError, RecursionError, SyntaxError) as error:
        result, status = {"status": "invalid", "diagnostic": str(error)}, 1
    print(json.dumps(result, sort_keys=True))
    return status


if __name__ == "__main__":
    sys.exit(main())
