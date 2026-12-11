"""Offline, test-only replay of the frozen native JUnit reader boundary."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import importlib
import io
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
LIFT_PREFIX = "lift record "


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


def edit_lift_record(test, edit):
    stream = test.find("system-out")
    if stream is None or stream.text is None:
        raise ValueError(f"missing lift output: {edit[1]}")
    lines = stream.text.splitlines(keepends=True)
    records = [(index, json.loads(line[len(LIFT_PREFIX):])) for index, line in enumerate(lines)
               if line.startswith(LIFT_PREFIX)]
    action = edit[2]
    target = edit[3]
    matches = [(index, record) for index, record in records
               if record[0] == ("complete" if action in ("remove_complete", "fixture_count") else "passed")
               and record[1] == target]
    if len(matches) != 1:
        raise ValueError(f"lift edit target is not unique: {edit}")
    index, record = matches[0]
    if action in ("remove_case", "remove_complete"):
        del lines[index]
    elif action == "duplicate_case":
        lines.insert(index + 1, lines[index])
    elif action == "subtests":
        if len(record[2]) != edit[4]:
            raise ValueError(f"lift subtest source changed: {edit}")
        if edit[5] == edit[4] - 1:
            record[2].pop()
        elif edit[5] == edit[4] + 1:
            record[2].append("synthetic extra subtest")
        else:
            raise ValueError(f"invalid subtest count edit: {edit}")
    elif action == "remove_operation":
        if record[3].get(edit[4]) != edit[5]:
            raise ValueError(f"lift operation source changed: {edit}")
        del record[3][edit[4]]
    elif action in ("operation_count", "fixture_count"):
        operations = record[2] if action == "fixture_count" else record[3]
        if operations.get(edit[4]) != edit[5]:
            raise ValueError(f"lift operation source changed: {edit}")
        if edit[6] is None:
            del operations[edit[4]]
        else:
            operations[edit[4]] = edit[6]
    else:
        raise ValueError(f"unknown lift edit: {action}")
    if action not in ("remove_case", "remove_complete", "duplicate_case"):
        ending = "\n" if lines[index].endswith("\n") else ""
        lines[index] = LIFT_PREFIX + json.dumps(record, ensure_ascii=False) + ending
    stream.text = "".join(lines)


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
            elif kind == "lift_record":
                edit_lift_record(found, edit)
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


def short_value(value):
    rendered = repr(value)
    if len(rendered) > 140:
        return f"{rendered[:100]}... (length {len(rendered)}, sha256 {digest(rendered.encode())[:12]})"
    return rendered


def typed_differences(observed, wanted, path="value"):
    """Compare the corpus JSON value model without Python's cross-type equality."""
    if type(observed) is not type(wanted):
        return [f"{path}: {type(observed).__name__} {short_value(observed)} != "
                f"{type(wanted).__name__} {short_value(wanted)}"]
    if isinstance(wanted, dict):
        errors = [f"{path}.{key}: unexpected field" for key in sorted(observed.keys() - wanted.keys())]
        errors += [f"{path}.{key}: missing field" for key in sorted(wanted.keys() - observed.keys())]
        for key in sorted(observed.keys() & wanted.keys()):
            errors.extend(typed_differences(observed[key], wanted[key], f"{path}.{key}"))
        return errors
    if isinstance(wanted, list):
        errors = []
        if len(observed) != len(wanted):
            errors.append(f"{path}: array length {len(observed)} != {len(wanted)}")
        for index, (actual_item, expected_item) in enumerate(zip(observed, wanted)):
            errors.extend(typed_differences(actual_item, expected_item, f"{path}[{index}]"))
        return errors
    return [] if observed == wanted else [f"{path}: {short_value(observed)} != {short_value(wanted)}"]


def compare(case, actual):
    errors = []
    for interface, expected in case["expect"].items():
        value = actual[interface]
        if interface.startswith("cli_"):
            for field in ("exit", "stdout", "stderr"):
                errors.extend(typed_differences(value[field], expected[field], f"{interface}.{field}"))
            for field in ("stdout", "stderr"):
                if value[field + "_hex"] != expected[field].encode("utf-8").hex():
                    errors.append(f"{interface}.{field} bytes differ")
        elif type(value["ok"]) is not bool or value["ok"] != expected["ok"]:
            errors.extend(typed_differences(value["ok"], expected["ok"], f"{interface}.ok"))
        elif not expected["ok"]:
            for field in ("error_type", "error"):
                errors.extend(typed_differences(value[field], expected[field], f"{interface}.{field}"))
        elif interface == "projection":
            evidence = value["value"]
            for field, wanted in expected["fields"].items():
                source_field = "cases" if field == "case_count" else field
                if source_field not in evidence:
                    errors.append(f"projection.{field}: missing field")
                    continue
                observed = len(evidence["cases"]) if field == "case_count" else evidence[field]
                errors.extend(typed_differences(observed, wanted, f"projection.{field}"))
    return errors


def check_case_ids(cases):
    identifiers = [case["id"] for case in cases]
    required = MANIFEST["required_cases"]
    if (len(identifiers) != len(set(identifiers)) or len(required) != len(set(required)) or
            set(identifiers) != set(required)):
        raise ValueError("missing or duplicate required corpus case")


def raw_differences(actual, frozen, case_ids):
    case_errors = {case_id: [] for case_id in case_ids}
    corpus_errors = []
    for case_id in sorted(actual.keys() - set(case_ids)):
        corpus_errors.append(f"raw: unexpected executed case {case_id}")
    for case_id in sorted((actual.keys() & set(case_ids)) - frozen.keys()):
        case_errors[case_id].append("raw: missing frozen case")
    for case_id in sorted(frozen.keys() - actual.keys() - set(case_ids)):
        corpus_errors.append(f"raw: unexpected frozen case {case_id}")
    for case_id in sorted(actual.keys() & frozen.keys() & set(case_ids)):
        case_errors[case_id].extend(typed_differences(actual[case_id], frozen[case_id], "raw"))
    return case_errors, corpus_errors


def replay(cases, check_raw=False, frozen=None):
    actual = {}
    case_errors = {case["id"]: [] for case in cases}
    corpus_errors = []
    unexecuted = set()
    with tempfile.TemporaryDirectory(prefix="forge-junit-corpus-") as temporary:
        for case in cases:
            folder = Path(temporary) / case["id"]
            try:
                folder.mkdir()
                prepare(case, folder)
                result = observe(case, folder)
                actual[case["id"]] = result
                case_errors[case["id"]].extend(compare(case, result))
            except Exception as error:
                unexecuted.add(case["id"])
                case_errors[case["id"]].append(f"harness could not execute: {error}")
    if check_raw:
        try:
            if frozen is None:
                frozen = json.loads((HERE / "observations.json").read_text())
            if not isinstance(frozen, dict):
                raise ValueError("raw observations root is not an object")
            raw_errors, global_errors = raw_differences(actual, frozen, case_errors)
            for case_id, errors in raw_errors.items():
                case_errors[case_id].extend(errors)
            corpus_errors.extend(global_errors)
            for case_id in sorted(set(case_errors) - set(frozen) - set(actual)):
                corpus_errors.append(f"raw: missing frozen observation for unexecuted case {case_id}")
        except (OSError, ValueError, TypeError) as error:
            corpus_errors.append(f"raw observation integrity: {error}")
    return actual, case_errors, unexecuted, corpus_errors


def dispositions(cases, case_errors, unexecuted):
    statuses = {case["id"]: ("UNEXECUTED" if case["id"] in unexecuted else
                             "FAILED" if case_errors[case["id"]] else "COMPLETE") for case in cases}
    totals = {status: list(statuses.values()).count(status) for status in ("COMPLETE", "FAILED", "UNEXECUTED")}
    return statuses, totals


def report(cases, case_errors, unexecuted, corpus_errors):
    statuses, totals = dispositions(cases, case_errors, unexecuted)
    for case in cases:
        print(f"{statuses[case['id']]} {case['id']}")
        for error in case_errors[case["id"]][:8]:
            print(f"{case['id']}: {error}", file=sys.stderr)
        if len(case_errors[case["id"]]) > 8:
            print(f"{case['id']}: {len(case_errors[case['id']]) - 8} further differences", file=sys.stderr)
    for error in corpus_errors:
        print(f"CORPUS: {error}", file=sys.stderr)
    print(f"{totals['COMPLETE']}/{len(cases)} complete; {totals['FAILED']} failed; "
          f"{totals['UNEXECUTED']} unexecuted; {len(corpus_errors)} corpus errors")
    failed = bool(totals["FAILED"] or totals["UNEXECUTED"] or corpus_errors)
    print("OVERALL FAILED" if failed else "OVERALL COMPLETE")
    return failed


def self_test(cases, actual):
    import copy

    wrong = copy.deepcopy(cases[0])
    first = next(iter(wrong["expect"]))
    wrong["expect"][first]["exit" if first.startswith("cli_") else "ok"] = 99
    assert compare(wrong, actual[cases[0]["id"]]), "wrong-expectation control escaped"
    print("SELF-TEST wrong expectation rejected")
    try:
        check_case_ids(cases[:-1])
    except ValueError:
        print("SELF-TEST missing required case rejected")
    else:
        raise AssertionError("missing-case control escaped")

    source = actual["ci5_complete_native"]
    baseline = copy.deepcopy(source)
    projection = copy.deepcopy(next(case for case in cases if case["id"] == "ci5_complete_native"))
    projection["expect"]["projection"]["fields"]["cases"] = baseline["projection"]["value"]["cases"]
    controls = [
        ("false to zero", lambda x: x["projection"]["value"]["cases"][0].__setitem__(2, 0)),
        ("integer to float", lambda x: x["projection"]["value"]["cases"][0].__setitem__(2, 0.0)),
        ("integer to string", lambda x: x["projection"]["value"]["cases"][0].__setitem__(2, "0")),
        ("reordered cases", lambda x: x["projection"]["value"]["cases"].reverse()),
        ("missing array element", lambda x: x["projection"]["value"]["cases"].pop()),
        ("changed nested value", lambda x: x["projection"]["value"]["cases"][0].__setitem__(0, "changed")),
    ]
    # A true marker is constructed from an existing observed false marker, then
    # challenged as an independently specified expectation.
    true_expected = copy.deepcopy(projection)
    true_expected["expect"]["projection"]["fields"]["cases"][0][2] = True
    true_actual = copy.deepcopy(baseline)
    true_actual["projection"]["value"]["cases"][0][2] = 1
    assert compare(true_expected, true_actual), "true/integer control escaped"
    for label, replacement in (("integer to float", 81.0), ("integer to string", "81")):
        changed_expectation = copy.deepcopy(projection)
        changed_expectation["expect"]["projection"]["fields"]["case_count"] = replacement
        assert compare(changed_expectation, baseline), f"partial {label} control escaped"
    for label, mutate in controls:
        changed = copy.deepcopy(baseline)
        mutate(changed)
        assert compare(projection, changed), f"partial {label} control escaped"
        errors, _ = raw_differences({"case": changed}, {"case": baseline}, ["case"])
        assert errors["case"], f"raw {label} control escaped"
    objects = [
        ("missing field", {"value": {"a": 1}}, {"value": {"a": 1, "b": 2}}),
        ("unexpected field", {"value": {"a": 1, "b": 2}}, {"value": {"a": 1}}),
        ("null omitted", {"value": {}}, {"value": {"a": None}}),
        ("empty stream omitted", {"value": {}}, {"value": {"system-out": ""}}),
        ("true to one", {"value": 1}, {"value": True}),
        ("integer to float", {"value": 1.0}, {"value": 1}),
        ("integer to numeric string", {"value": "1"}, {"value": 1}),
    ]
    for label, observed, wanted in objects:
        errors, _ = raw_differences({"case": observed}, {"case": wanted}, ["case"])
        assert errors["case"], f"raw {label} control escaped"
    multi_actual = {"one": {"a": False, "b": 1}, "two": {"a": False}}
    multi_frozen = {"one": {"a": 0, "b": "1"}, "two": {"a": 0}}
    multi_errors, global_errors = raw_differences(multi_actual, multi_frozen, ["one", "two"])
    assert len(multi_errors["one"]) == 2 and len(multi_errors["two"]) == 1 and not global_errors
    reordered = {"case": {"a": 1, "b": [False]}}
    equivalent = {"case": {"b": [False], "a": 1}}
    assert not raw_differences(reordered, equivalent, ["case"])[0]["case"]
    print("SELF-TEST typed projection and complete raw comparison controls passed")

    one = {"one": multi_errors["one"][:1], "two": [], "three": []}
    sample = [{"id": name} for name in one]
    def check_report(errors, unexecuted, global_errors, statuses, summary, exit_status):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            actual_exit = report(sample, errors, unexecuted, global_errors)
        assert actual_exit == exit_status and all(f"{state} {name}" in out.getvalue() for name, state in statuses.items())
        assert summary in out.getvalue()

    check_report(one, set(), [], {"one": "FAILED", "two": "COMPLETE", "three": "COMPLETE"},
                 "2/3 complete; 1 failed; 0 unexecuted; 0 corpus errors", True)
    one["one"] = multi_errors["one"]
    one["two"] = multi_errors["two"]
    check_report(one, set(), [], {"one": "FAILED", "two": "FAILED", "three": "COMPLETE"},
                 "1/3 complete; 2 failed; 0 unexecuted; 0 corpus errors", True)
    one["three"].append("harness could not execute")
    check_report(one, {"three"}, [], {"one": "FAILED", "two": "FAILED", "three": "UNEXECUTED"},
                 "0/3 complete; 2 failed; 1 unexecuted; 0 corpus errors", True)
    clean = {name: [] for name in one}
    check_report(clean, set(), ["missing or duplicate required corpus case"],
                 {name: "COMPLETE" for name in one},
                 "3/3 complete; 0 failed; 0 unexecuted; 1 corpus errors", True)
    broken = copy.deepcopy(cases[0])
    broken["id"] = "broken"
    broken["input"] = "nonexistent"
    _, errors, unexecuted, global_errors = replay([broken])
    assert unexecuted == {"broken"} and "harness could not execute" in errors["broken"][0] and not global_errors
    _, _, _, global_errors = replay([cases[0]], check_raw=True, frozen=[])
    assert global_errors and "root is not an object" in global_errors[0]
    print("SELF-TEST replay accounting controls passed")


def execute(args):
    global host_evidence, native_oracles
    sys.path.insert(0, str(ROOT / "tools"))
    host_evidence = importlib.import_module("host_evidence")
    native_oracles = importlib.import_module("native_oracles")
    cases = MANIFEST["cases"]
    corpus_errors = []
    try:
        check_case_ids(cases)
    except ValueError as error:
        corpus_errors.append(str(error))
    actual, case_errors, unexecuted, raw_corpus_errors = replay(cases, args.check_raw)
    corpus_errors.extend(raw_corpus_errors)
    if args.record:
        args.record.write_text(json.dumps(actual, indent=2, ensure_ascii=False) + "\n")
    if args.self_test:
        try:
            self_test(cases, actual)
        except (AssertionError, KeyError, IndexError, TypeError) as error:
            corpus_errors.append(f"self-test failed: {error}")
    return report(cases, case_errors, unexecuted, corpus_errors)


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
        try:
            materialize_frozen_sources(ROOT)
            verify_sources()
        except (OSError, ValueError, KeyError) as error:
            print(f"CORPUS: historical source or archive integrity: {error}", file=sys.stderr)
            print("OVERALL FAILED")
            return 1
        return execute(args)


if __name__ == "__main__":
    sys.exit(main())
