"""Offline, test-only replay of the frozen native JUnit reader boundary."""

import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from xml.etree import ElementTree
from zipfile import ZipFile


CHECKOUT = Path(__file__).resolve().parents[4]
ROOT = CHECKOUT
HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "cases.json").read_text())
MEMBERS = {}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git_source(commit, name):
    result = subprocess.run(["git", "show", f"{commit}:{name}"], cwd=CHECKOUT, capture_output=True)
    if result.returncode:
        raise ValueError(f"frozen source unavailable: {commit}:{name}: {result.stderr.decode(errors='replace')}")
    return result.stdout


def materialize_frozen_sources(folder):
    commit = MANIFEST["baseline_commit"]
    for name in MANIFEST["sources"]:
        item = folder / name
        item.parent.mkdir(parents=True, exist_ok=True)
        item.write_bytes(git_source(commit, name))
    for name, spec in MANIFEST["archives"].items():
        item = folder / name
        item.parent.mkdir(parents=True, exist_ok=True)
        item.write_bytes(git_source(spec.get("source_ref", commit), name))


def verify_sources():
    for name, wanted in MANIFEST["sources"].items():
        actual = digest((ROOT / name).read_bytes())
        if actual != wanted:
            raise ValueError(f"source applicability: {name}: {actual} != {wanted}")
    if "supplemental_sources" in MANIFEST:
        supplement = MANIFEST["supplemental_sources"]
        for name, wanted in supplement["sources"].items():
            actual = digest(git_source(supplement["commit"], name))
            if actual != wanted:
                raise ValueError(f"supplemental source applicability: {name}: {actual} != {wanted}")
    for name, spec in MANIFEST["archives"].items():
        archive = ROOT / name
        if digest(archive.read_bytes()) != spec["sha256"]:
            raise ValueError(f"archive integrity: {name}")
        if spec.get("format", "zip") == "zip":
            with ZipFile(archive) as zipped:
                for member, wanted in spec["members"].items():
                    info = zipped.getinfo(member)
                    data = zipped.read(info)
                    if info.is_dir() or info.filename != member or digest(data) != wanted:
                        raise ValueError(f"member integrity: {name}!{member}")
                    MEMBERS[(name, member)] = data
        elif spec["format"] == "tar.xz":
            with tarfile.open(archive, "r:xz") as packaged:
                selected = [item for item in packaged if item.name in spec["members"]]
                if len(selected) != len(spec["members"]):
                    raise ValueError(f"member inventory: {name}")
                for info in selected:
                    data = packaged.extractfile(info).read() if info.isfile() else b""
                    if not info.isfile() or digest(data) != spec["members"][info.name]:
                        raise ValueError(f"member integrity: {name}!{info.name}")
                    MEMBERS[(name, info.name)] = data
        else:
            raise ValueError(f"unsupported archive format: {name}")


def source_bytes(spec):
    if "file" in spec:
        return (HERE / spec["file"]).read_bytes()
    return MEMBERS[(spec["archive"], spec["member"])]


def prepare(case, folder):
    report = folder / "report.xml"
    if case.get("input") == "directory":
        report.mkdir()
    elif case.get("input") != "missing":
        report.write_bytes(source_bytes(MANIFEST["inputs"][case["input"]]))
    if "inventory" in case:
        (folder / "inventory.json").write_bytes(source_bytes(MANIFEST["inputs"][case["inventory"]]))
    edits = case.get("edits", [])
    if edits:
        tree = ElementTree.parse(report)
        suite = tree.getroot()
        cases = suite.findall(".//testcase")
        for edit in edits:
            kind = edit[0]
            name = edit[1]
            found = next((item for item in cases if item.get("name") == name), None)
            if kind == "remove":
                for parent in suite.iter():
                    if found in list(parent):
                        parent.remove(found)
                        break
            elif kind == "duplicate":
                suite.append(ElementTree.fromstring(ElementTree.tostring(found)))
            elif kind == "status":
                if edit[2] is None:
                    found.attrib.pop("status", None)
                else:
                    found.set("status", edit[2])
            elif kind == "marker":
                ElementTree.SubElement(found, edit[2]).text = "synthetic control"
            elif kind == "stream":
                stream = found.find(edit[2])
                if edit[3] is None:
                    if stream is not None:
                        found.remove(stream)
                elif stream is None:
                    ElementTree.SubElement(found, edit[2]).text = edit[3]
                else:
                    stream.text = edit[3]
            elif kind == "name":
                found.attrib.pop("name", None)
            elif kind == "add":
                ElementTree.SubElement(suite, "testcase", name=name, status="run")
            else:
                raise ValueError(f"unknown edit: {kind}")
        report.write_bytes(ElementTree.tostring(suite, encoding="utf-8"))
    if case.get("inventory_edit"):
        inventory = folder / "inventory.json"
        data = json.loads(inventory.read_bytes())
        edit = case["inventory_edit"]
        if edit[0] == "remove":
            data["tests"] = [t for t in data["tests"] if t["name"] != edit[1]]
        elif edit[0] == "duplicate":
            data["tests"].append(next(t for t in data["tests"] if t["name"] == edit[1]))
        elif edit[0] == "change_lift_watchdog":
            test = next(t for t in data["tests"] if t["name"] == "lift_general")
            next(p for p in test["properties"] if p["name"] == "TIMEOUT")["value"] = 1
        else:
            raise ValueError("unknown inventory edit")
        inventory.write_text(json.dumps(data))
    if report.is_file():
        (folder / "required-tests.xml").write_bytes(report.read_bytes())
    return report


def observe(case, folder):
    report = folder / "report.xml"
    result = {}
    for interface in case["expect"]:
        if interface.startswith("cli_"):
            args = [sys.executable, "-B", str(ROOT / "tools/native_oracles.py")]
            if "argv" in case:
                args += case["argv"]
            else:
                if interface == "cli_release":
                    args += ["--suite", "release"]
                args += ["--ctest-regex"] if case.get("regex") else ["report.xml"]
            run = subprocess.run(args, cwd=folder, capture_output=True)
            result[interface] = {"exit": run.returncode, "stdout": run.stdout.decode("utf-8", "replace"),
                                 "stderr": run.stderr.decode("utf-8", "replace"),
                                 "stdout_hex": run.stdout.hex(), "stderr_hex": run.stderr.hex()}
        else:
            try:
                if interface == "projection":
                    previous = Path.cwd()
                    try:
                        os.chdir(folder)
                        value = native_oracles.junit_evidence(Path("report.xml"))
                    finally:
                        os.chdir(previous)
                    result[interface] = {"ok": True, "value": value}
                elif interface == "producer":
                    host_evidence.native_tests(folder)
                    result[interface] = {"ok": True}
                else:
                    raise ValueError(f"unknown interface: {interface}")
            except Exception as error:
                result[interface] = {"ok": False, "error_type": type(error).__name__, "error": str(error)}
    return result


def compare(case, actual):
    errors = []
    for interface, expected in case["expect"].items():
        value = actual[interface]
        if interface.startswith("cli_"):
            for field in ("exit", "stdout", "stderr"):
                if value[field] != expected[field]:
                    errors.append(f"{interface}.{field}: {value[field]!r} != {expected[field]!r}")
            for field in ("stdout", "stderr"):
                if value[field + "_hex"] != expected[field].encode("utf-8").hex():
                    errors.append(f"{interface}.{field} bytes differ")
        elif expected["ok"] != value["ok"]:
            errors.append(f"{interface}.ok: {value['ok']} != {expected['ok']}")
        elif not expected["ok"]:
            for field in ("error_type", "error"):
                if value[field] != expected[field]:
                    errors.append(f"{interface}.{field}: {value[field]!r} != {expected[field]!r}")
        elif interface == "projection":
            evidence = value["value"]
            for field, wanted in expected["fields"].items():
                observed = len(evidence["cases"]) if field == "case_count" else evidence[field]
                if observed != wanted:
                    errors.append(f"projection.{field}: {observed!r} != {wanted!r}")
    return errors


def check_case_ids(cases):
    identifiers = [case["id"] for case in cases]
    if len(identifiers) != len(set(identifiers)) or set(identifiers) != set(MANIFEST["required_cases"]):
        raise ValueError("missing or duplicate required corpus case")


def replay(cases, check_raw=False):
    actual = {}
    failures = []
    unexecuted = []
    with tempfile.TemporaryDirectory(prefix="forge-junit-corpus-") as temporary:
        for case in cases:
            folder = Path(temporary) / case["id"]
            try:
                folder.mkdir()
                prepare(case, folder)
                result = observe(case, folder)
                actual[case["id"]] = result
                failures.extend(f"{case['id']}: {error}" for error in compare(case, result))
            except Exception as error:
                unexecuted.append(case["id"])
                failures.append(f"{case['id']}: harness could not execute: {error}")
    if check_raw and not unexecuted:
        frozen = json.loads((HERE / "observations.json").read_text())
        if actual != frozen:
            failures.append("raw incumbent observations differ from observations.json")
    return actual, failures, unexecuted


def execute(args):
    global host_evidence, native_oracles
    sys.path.insert(0, str(ROOT / "tools"))
    host_evidence = importlib.import_module("host_evidence")
    native_oracles = importlib.import_module("native_oracles")
    cases = MANIFEST["cases"]
    check_case_ids(cases)
    actual, failures, unexecuted = replay(cases, args.check_raw)
    if args.record:
        args.record.write_text(json.dumps(actual, indent=2, ensure_ascii=False) + "\n")
    if args.self_test:
        import copy
        wrong = copy.deepcopy(cases[0])
        first = next(iter(wrong["expect"]))
        if first.startswith("cli_"):
            wrong["expect"][first]["exit"] = 99
        else:
            wrong["expect"][first]["ok"] = not wrong["expect"][first]["ok"]
        try:
            check_case_ids(cases[:-1])
            failures.append("missing-case control escaped")
        except ValueError:
            print("SELF-TEST missing required case rejected")
        if not compare(wrong, actual[cases[0]["id"]]):
            failures.append("wrong-expectation control escaped")
        else:
            print("SELF-TEST wrong expectation rejected")
    for case in cases:
        status = ("UNEXECUTED" if case["id"] in unexecuted else
                  "FAILED" if any(e.startswith(case["id"] + ":") for e in failures) else "COMPLETE")
        print(f"{status} {case['id']}")
    for error in failures:
        print(error, file=sys.stderr)
    failed_cases = {e.split(":", 1)[0] for e in failures}
    print(f"{len(cases) - len(failed_cases)}/{len(cases)} complete; "
          f"{len(failed_cases - set(unexecuted))} failed; {len(unexecuted)} unexecuted")
    return bool(failures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, help="write observed results for human review; never updates expectations")
    parser.add_argument("--self-test", action="store_true", help="challenge comparison with wrong and missing expectations")
    parser.add_argument("--check-raw", action="store_true")
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        raise ValueError("replay requires Python 3.12 for exact parser diagnostics")
    global ROOT
    with tempfile.TemporaryDirectory(prefix="forge-junit-source-") as temporary:
        ROOT = Path(temporary)
        materialize_frozen_sources(ROOT)
        verify_sources()
        return execute(args)


if __name__ == "__main__":
    sys.exit(main())
