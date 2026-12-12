"""Compare canonical lift-inventory failures on authenticated report inputs."""

from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree as ET

import validate as reader
from validate import REPLAY, assert_equal, read_json

GROUPS = ("lift_general", "lift_cyclic_state", "lift_writable_code")
BEHAVIOR = ("codegen", "differential", "native")
INVENTORY = Path("tests/integration/lift-inventory.json")
TRUNCATION = "[This part of the test output was removed since it exceeds the threshold of "
ACCESS_ERRORS = {"FileNotFoundError", "PermissionError", "IsADirectoryError"}
PRODUCER_MISSING = "Missing, skipped, failed or unexpected mandatory native CTest"
GO_INVENTORY_REASONS = {
    "missing_file": "no such file or directory",
    "unreadable": "permission denied",
    "directory": "is a directory",
    "empty_file": "unexpected EOF",
    "empty_object": "unexpected lift group inventory",
    "malformed_json": "expected group case object",
    "duplicate_operation_key": 'duplicate object member name "forge lift"',
    "missing_group": "unexpected lift group inventory",
    "unexpected_group": "unexpected lift group inventory",
    "empty_group": "empty or missing group lift_cyclic_state",
    "duplicate_assignment": "duplicate assignment of Lift.test_direct_call_to_linker_import_thunk",
    "invalid_case_structure": 'within "/lift_cyclic_state/Lift.test_cyclic_state_and_reachability"',
    "missing_operations": 'incomplete case definition "Lift.test_direct_call_to_linker_import_thunk"',
    "invalid_operations": 'incomplete case definition "Lift.test_direct_call_to_linker_import_thunk"',
    "negative_operation_count": "expected a nonnegative integer count",
    "boolean_operation_count": "expected a nonnegative integer count",
    "float_operation_count": "expected a nonnegative integer count",
}


@dataclass(frozen=True)
class Inventory:
    name: str
    edit: str
    data: bytes | None = None
    layout: str = "file"


@dataclass(frozen=True)
class Expected:
    policy: str = "result"
    evidence: str = "result"
    missing: tuple[str, ...] = ()


@dataclass(frozen=True)
class Trial:
    name: str
    report: bytes
    inventory: Inventory
    python: Expected
    go: Expected
    reason: str = ""
    report_edit: str = "Use the retained CI.5 Dev member"


MISSING = Inventory("missing_file", "Remove the file", layout="absent")
UNREADABLE = "Remove all permissions from the regular file"
DIRECTORY = Inventory("directory", "Replace the file with a directory", layout="directory")
MALFORMED = Inventory("malformed_json", "Replace the contents with an unfinished object", b'{"lift_general":')
FIFO = Inventory("fifo", "Replace the file with a FIFO without a writer", layout="fifo")
FAIL_CLOSED = Expected("inventory", "inventory")


def inventory_trials(native, canonical):
    config = Inventory("canonical", "Use pinned inventory bytes", canonical)
    yield Trial("canonical", native, config, Expected(), Expected())
    for variant, error in ((MISSING, "FileNotFoundError"),
                           (Inventory("unreadable", UNREADABLE, canonical, "unreadable"), "PermissionError"),
                           (DIRECTORY, "IsADirectoryError")):
        yield Trial(variant.name, native, variant, Expected(error, error), FAIL_CLOSED,
                    "Classify filesystem failure at the candidate boundary")

    first_case = b'    "Lift.test_atomic_publication": {\n      "subtests": [],\n      "operations": {\n'
    count = b'        "forge lift": 3\n'
    for variant in (
        Inventory("empty_file", "Replace with zero bytes", b""),
        Inventory("empty_object", "Replace with an empty object", b"{}"),
        MALFORMED,
        Inventory("duplicate_operation_key", "Repeat forge lift in the first case",
                  replace_once(canonical, first_case + count,
                               first_case + b'        "forge lift": 3, "forge lift": 3\n')),
    ):
        yield Trial(variant.name, native, variant, Expected(missing=GROUPS), FAIL_CLOSED,
                    "Use a configuration diagnostic in place of missing lift groups")

    data = json.loads(canonical)
    general, cyclic, writable = GROUPS
    case_name = "Lift.test_direct_call_to_linker_import_thunk"
    assert_equal(data[general][case_name]["operations"]["forge lift"], 1)
    first_cyclic = next(iter(data[cyclic]))

    def variant(name, edit, mutate, missing=GROUPS):
        tree = deepcopy(data)
        mutate(tree)
        spec = Inventory(name, edit, json.dumps(tree, ensure_ascii=False, indent=2).encode() + b"\n")
        reason = ("Reject invalid configuration accepted by Python numeric equality" if not missing else
                  "Use a configuration diagnostic in place of missing lift groups")
        return Trial(name, native, spec, Expected(missing=missing), FAIL_CLOSED, reason)

    yield variant("missing_group", f"Remove {writable}",
                  lambda tree: tree.pop(writable))
    yield variant("unexpected_group", "Add lift_extra alongside the three existing groups",
                  lambda tree: tree.update(lift_extra={}))
    yield variant("empty_group", f"Empty {cyclic}",
                  lambda tree: tree.update({cyclic: {}}))
    yield variant("duplicate_assignment", f"Assign {case_name} to {cyclic}, too",
                  lambda tree: tree[cyclic].update({case_name: tree[general][case_name]}))
    yield variant("invalid_case_structure", f"Replace {first_cyclic}'s case object with an array",
                  lambda tree: tree[cyclic].update({first_cyclic: []}), (cyclic,))
    yield variant("missing_operations", f"Remove operations from {case_name}",
                  lambda tree: tree[general][case_name].pop("operations"), (general,))
    yield variant("invalid_operations", f"Replace operations with null for {case_name}",
                  lambda tree: tree[general][case_name].update(operations=None), (general,))
    for name, value, missing in (("negative_operation_count", -1, (general,)),
                                 ("boolean_operation_count", True, ()),
                                 ("float_operation_count", 1.0, ())):
        yield variant(name, f"Replace forge lift count 1 with {json.dumps(value)} for {case_name}",
                      lambda tree: tree[general][case_name]["operations"].update({"forge lift": value}), missing)

    tree = ET.fromstring(native)
    change_observation(tree, writable)
    yield Trial("invalid_observation", xml_bytes(tree), config, Expected(missing=(writable,)),
                Expected(missing=(writable,)), report_edit=f"Corrupt the {writable} completion record")


def replace_once(data, before, after):
    assert_equal(data.count(before), 1)
    return data.replace(before, after, 1)


def testcase(tree, name):
    matches = tree.findall(f".//testcase[@name='{name}']")
    assert_equal(len(matches), 1)
    return matches[0]


def change_observation(tree, group):
    out = testcase(tree, group).find("system-out")
    assert out is not None and out.text is not None
    marker = f'lift record ["complete", "{group}",'
    assert_equal(out.text.count(marker), 1)
    out.text = out.text.replace(marker, 'lift record [INVALID,', 1)


def xml_bytes(tree):
    return ET.tostring(tree, encoding="utf-8").replace(b"\r", b"&#13;")


def retain_only_lifts(tree, kept):
    for parent in tree.iter():
        for child in parent.findall("testcase"):
            if child.get("name") in GROUPS and child.get("name") not in kept:
                parent.remove(child)


def compound_trials(native):
    general = GROUPS[0]
    report_edits = {
        "truncated_stdout": "Insert the truncation marker in the first cli stdout",
        "truncated_stderr": "Insert the truncation marker in the first cli stderr",
        "anonymous": "Append a testcase with status run and no name",
        "missing_cli": "Set cli status to notrun",
        "failed_lift": f"Add a failure marker to {general}",
        "duplicate_lift": f"Copy the complete {general} testcase to the end",
    }
    # The original authenticated native member tests multiple eligible groups
    # against each inventory variant. The compound edits keep that shape
    # unless explicitly testing the ineligible path.
    for label, precedence in (("truncated_stdout", "system-out"),
                              ("truncated_stderr", "system-err"),
                              ("anonymous", "name"),
                              ("missing_cli", "result"),
                              ("failed_lift", "result"),
                              ("duplicate_lift", "result")):
        tree = ET.fromstring(native)
        extra_missing = ()
        if precedence in ("system-out", "system-err"):
            cli = testcase(tree, "cli")
            first_stream = cli.find(precedence)
            if first_stream is not None:
                cli.remove(first_stream)
            cli.insert(0, ET.Element(precedence))
            cli[0].text = TRUNCATION
        elif label == "anonymous":
            ET.SubElement(tree, "testcase", status="run")
        elif label == "missing_cli":
            testcase(tree, "cli").set("status", "notrun")
            extra_missing = ("cli",)
        elif label == "failed_lift":
            ET.SubElement(testcase(tree, general), "failure")
        else:
            tree.append(deepcopy(testcase(tree, general)))

        for spec in (MISSING, MALFORMED):
            os_error = "FileNotFoundError"
            py = (Expected(os_error, os_error if precedence == "result" else precedence)
                  if spec == MISSING else Expected(precedence, precedence, extra_missing + GROUPS))
            go = Expected("inventory", "inventory" if precedence == "result" else precedence)
            yield Trial(f"{label}__{spec.name}", xml_bytes(tree), spec, py, go,
                        "Required inventory wins in Go policy. Evidence keeps name and stream precedence",
                        report_edits[label])

        if label in ("failed_lift", "duplicate_lift"):
            retain_only_lifts(tree, (general,))
            yield Trial(f"{label}__only_ineligible_lift", xml_bytes(tree), MISSING,
                        Expected(missing=GROUPS), Expected(missing=GROUPS),
                        report_edit=report_edits[label] + " and remove the other lift groups")

    tree = ET.fromstring(native)
    retain_only_lifts(tree, (general,))
    change_observation(tree, general)
    yield Trial("invalid_observation__missing_file", xml_bytes(tree), MISSING,
                Expected(missing=GROUPS), FAIL_CLOSED,
                "Python parses the invalid observation first. Go requires inventory first",
                f"Corrupt the {general} completion record and remove the other lift groups")


@contextmanager
def installed(path, variant, canonical):
    assert_equal(path.read_bytes(), canonical)
    path.unlink()
    try:
        if variant.layout == "directory":
            path.mkdir()
        elif variant.layout == "fifo":
            os.mkfifo(path, 0o600)
        elif variant.layout != "absent":
            assert variant.data is not None
            path.write_bytes(variant.data)
            assert_equal(path.read_bytes(), variant.data)
            if variant.layout == "unreadable":
                path.chmod(0)

        error = None
        if variant.layout in ("directory", "unreadable", "absent"):
            try:
                path.read_bytes()
            except OSError as problem:
                error = problem
        yield error
    finally:
        if variant.layout == "directory":
            path.rmdir()
        else:
            if variant.layout == "unreadable" and path.exists():
                path.chmod(0o600)
            path.unlink(missing_ok=True)
        path.write_bytes(canonical)


def run(args, folder):
    return subprocess.run(args, cwd=folder, capture_output=True, check=False, timeout=30)


def projection_from_facts(facts, missing):
    rows, behavior, stderr = [], {}, {}
    for case in facts["cases"]:
        attrs = case["attributes"]
        name = attrs["name"]
        rows.append([name, attrs.get("status"), case["failure"], case["skipped"], case["error"]])
        if name in BEHAVIOR:
            for key, streams in (("system_out", behavior), ("system_err", stderr)):
                if case[key] is not None:
                    streams[name] = case[key]
    return dict(cases=sorted(rows, key=lambda row: row[0]), behavior=behavior,
                stderr=stderr, missing_oracles=list(missing))


def missing_text(missing):
    return ("Required CTest oracles did not pass exactly once: " + ", ".join(missing)
            + ". Activate the documented build-tools environment before running the native gate.\n")


def truncation_text(channel):
    return f"cli: truncated CTest {channel}"


def check_policy_bytes(exit_code, stdout, stderr, expectation, access):
    kind = expectation.policy
    if kind == "name":
        assert_equal([exit_code, stdout, stderr.splitlines()[-1:]], [1, "", ["KeyError: 'name'"]])
        return
    if kind in ACCESS_ERRORS:
        assert_equal(type(access).__name__, kind)
        error = f"Could not validate mandatory CTest results: {access}\n"
    elif kind in ("system-out", "system-err"):
        error = f"Could not validate mandatory CTest results: {truncation_text(kind)}\n"
    else:
        assert_equal(kind, "result")
        error = missing_text(expectation.missing) if expectation.missing else ""
    assert_equal([exit_code, stdout, stderr], [int(bool(error)), "", error])


def expected_python_evidence(facts, expected, access):
    kind = expected.evidence
    if kind == "result":
        return {"ok": True, "value": projection_from_facts(facts, expected.missing)}
    if kind in ACCESS_ERRORS:
        assert_equal(type(access).__name__, kind)
        return {"ok": False, "error_type": kind, "error": str(access)}
    if kind == "name":
        return {"ok": False, "error_type": "KeyError", "error": "'name'"}
    return {"ok": False, "error_type": "ValueError", "error": truncation_text(kind)}


def expected_producer(projection):
    if not projection["ok"]:
        return projection
    if projection["value"]["missing_oracles"]:
        return {"ok": False, "error_type": "ValueError", "error": PRODUCER_MISSING}
    return {"ok": True}


def inventory_diagnostic(result, report, inventory, reason):
    assert_equal([result.returncode, result.stdout.hex()], [3, ""])
    value = read_json(result.stderr)
    message = value.get("message")
    assert_equal(type(message).__name__, "str")
    assert_equal(str(inventory) in message, True)
    assert_equal(value, dict(schema_version=1, kind="input_access", code="lift_inventory",
                             message=message, path=str(report)))
    if reason not in message:
        raise ValueError(f"missing inventory cause {reason!r} in {message!r}")


def go_args(binary, mode, root, report):
    return [binary, mode, "--root", root, "--", report]


def check_go(result, mode, expected, facts, report, inventory, variant):
    kind = expected.policy if mode == "--policy" else expected.evidence
    if kind == "inventory":
        inventory_diagnostic(result, report, inventory, GO_INVENTORY_REASONS[variant.name])
    elif kind == "name" or (mode == "--evidence" and kind in ("system-out", "system-err")):
        if kind == "name":
            index = next(i for i, case in enumerate(facts["cases"]) if "name" not in case["attributes"])
            code, message = "missing_name", f"testcase[{index}] is missing the 'name' attribute"
        else:
            code, message = "truncated", truncation_text(kind)
        assert_equal([result.returncode, result.stdout.hex()], [1, ""])
        assert_equal(read_json(result.stderr), dict(schema_version=1, kind="policy", code=code,
                                                    message=message, path=str(report)))
    elif mode == "--policy":
        check_policy_bytes(result.returncode, result.stdout.decode(), result.stderr.decode(), expected, None)
    else:
        assert_equal(kind, "result")
        assert_equal([result.returncode, result.stderr.hex()], [0, ""])
        assert_equal(read_json(result.stdout), projection_from_facts(facts, expected.missing))


def normalized(text, root, folder):
    return text.replace(str(folder), "<case>").replace(str(root), "<authority>")


def output_record(result, root, folder):
    return {"exit": result.returncode, "stdout_bytes": len(result.stdout),
            "stdout_sha256": REPLAY.digest(result.stdout),
            "stderr": normalized(result.stderr.decode(), root, folder)}


def evidence_record(observation, root, folder):
    if not observation["ok"]:
        return {**observation, "error": normalized(observation["error"], root, folder)}
    value = observation["value"]
    return {"ok": True, "rows": len(value["cases"]), "missing_oracles": value["missing_oracles"],
            "projection_sha256": REPLAY.digest(json.dumps(value, sort_keys=True).encode())}


def observe_trial(binary, trial, work, root, canonical, owner, producer, ctest_inventory):
    folder = work / trial.name
    folder.mkdir()
    report = folder / "report.xml"
    report.write_bytes(trial.report)
    producer_report = folder / "required-tests.xml"
    producer_report.write_bytes(trial.report)
    (folder / "inventory.json").write_bytes(ctest_inventory)
    assert_equal(report.read_bytes(), producer_report.read_bytes())
    inventory = root / INVENTORY
    facts = reader.elementtree_facts(ET.parse(report))
    with installed(inventory, trial.inventory, canonical) as access:
        if trial.inventory.layout == "unreadable" and access is None:
            return {"id": trial.name, "disposition": "not reproducible for this account"}
        expected_evidence = expected_python_evidence(facts, trial.python, access)
        policy = run([sys.executable, "-B", owner.__file__, "report.xml"], folder)
        check_policy_bytes(policy.returncode, policy.stdout.decode(), policy.stderr.decode(), trial.python, access)
        evidence = reader.call_original(owner.junit_evidence, report)
        admission = reader.call_original(producer.native_tests, folder)
        assert_equal(evidence, expected_evidence)
        assert_equal(admission, expected_producer(expected_evidence))

        parsed, problem = reader.candidate(binary, report)
        assert_equal(problem, None)
        assert_equal(parsed, facts)
        combined = reader.policy_results({"expect": {"cli_native": {}, "projection": {}, "producer": {}}},
                                         folder, parsed, owner, producer)
        adapted_cli = combined["cli_native"]
        check_policy_bytes(adapted_cli["exit"], adapted_cli["stdout"], adapted_cli["stderr"], trial.python, access)
        if trial.python.policy != "name":
            assert_equal([adapted_cli["stdout_hex"], adapted_cli["stderr_hex"]],
                         [policy.stdout.hex(), policy.stderr.hex()])
        assert_equal(combined["projection"], evidence)
        assert_equal(combined["producer"], admission)

        candidate = {}
        for mode in ("--policy", "--evidence"):
            result = run(go_args(binary, mode, root, report), folder)
            check_go(result, mode, trial.go, facts, report, inventory, trial.inventory)
            record = output_record(result, root, folder)
            if mode == "--evidence" and result.returncode == 0:
                record.update(evidence_record({"ok": True, "value": read_json(result.stdout)}, root, folder))
            candidate[mode[2:]] = record

    python_policy = output_record(policy, root, folder)
    if trial.python.policy == "result":
        python_policy["missing_oracles"] = list(trial.python.missing)
    if trial.go.policy == "result":
        candidate["policy"]["missing_oracles"] = list(trial.go.missing)
    if not admission["ok"]:
        admission["error"] = normalized(admission["error"], root, folder)
    return {
        "id": trial.name, "report_edit": trial.report_edit, "report_sha256": REPLAY.digest(trial.report),
        "inventory": {"edit": trial.inventory.edit, "layout": trial.inventory.layout,
                      "sha256": REPLAY.digest(trial.inventory.data) if trial.inventory.data is not None else None,
                      "access_error": type(access).__name__ if access is not None else None},
        "python": {"policy": python_policy, "evidence": evidence_record(evidence, root, folder)},
        "go_facts_with_pinned_python": {"policy": "final exception line" if trial.python.policy == "name" else "exact",
                                        "evidence": "exact", "producer": "exact"},
        "candidate": candidate, "python_producer": admission,
        "d04_difference_proposed": trial.reason or None,
    }


# Run the Python projection in a subprocess so an accidental FIFO read is
# bounded by the same timeout as the candidate. This wrapper is not a Python CLI.
PROJECT = """\
import json
from pathlib import Path
import sys
root, report = map(Path, sys.argv[1:])
sys.path.insert(0, str(root / "tools"))
import native_oracles
assert Path(native_oracles.__file__) == root / "tools/native_oracles.py"
assert Path(native_oracles.validate_output.__code__.co_filename) == root / "tests/integration/lift_inventory.py"
print(json.dumps(native_oracles.junit_evidence(report)))
"""


def lazy_trials(binary, work, root, canonical, native, release, owner):
    folder = work / "lazy"
    folder.mkdir()
    native_report = folder / "no-lift.xml"
    tree = ET.fromstring(native)
    retain_only_lifts(tree, ())
    native_report.write_bytes(xml_bytes(tree))
    release_report = folder / "release.xml"
    release_report.write_bytes(release)
    complete_report = folder / "dev.xml"
    complete_report.write_bytes(native)
    native_facts = reader.elementtree_facts(ET.parse(native_report))
    complete_facts = reader.elementtree_facts(ET.parse(complete_report))
    inventory = root / INVENTORY
    results = []
    for variant in (MISSING, FIFO):
        with installed(inventory, variant, canonical):
            for suite, selection in (("native", owner.REQUIRED), ("release", owner.RELEASE_REQUIRED)):
                py_args = ["--suite", suite, "--ctest-regex"]
                expected = ("^(" + "|".join(selection) + ")$\n").encode()
                python = run([sys.executable, "-B", owner.__file__, *py_args], folder)
                go = run([binary, "--policy", "--root", root, *py_args], root)
                for attempt in (python, go):
                    assert_equal([attempt.returncode, attempt.stdout.hex(), attempt.stderr.hex()],
                                 [0, expected.hex(), ""])
                results.append({"id": f"{suite}_filter__{variant.name}", "inventory": variant.layout,
                                "python": output_record(python, root, folder),
                                "go": output_record(go, root, folder)})

            go = run([binary, "--", complete_report], root)
            assert_equal([go.returncode, go.stderr.hex()], [0, ""])
            assert_equal(read_json(go.stdout), complete_facts)
            results.append({"id": f"parser_only__{variant.name}", "inventory": variant.layout,
                            "report_sha256": REPLAY.digest(native), "go": output_record(go, root, folder)})

            for label, report, py_args, expected, mode in (
                ("release_policy", release_report, ["--suite", "release"], Expected(), "--policy"),
                ("release_policy_on_native_report", complete_report, ["--suite", "release"], Expected(), "--policy"),
                ("native_policy_no_eligible_groups", native_report, [], Expected(missing=GROUPS), "--policy"),
                ("evidence_no_eligible_groups", native_report, [], Expected(missing=GROUPS), "--evidence"),
            ):
                if mode == "--policy":
                    python = run([sys.executable, "-B", owner.__file__, *py_args, report], folder)
                    check_policy_bytes(python.returncode, python.stdout.decode(), python.stderr.decode(),
                                       expected, None)
                    go = run([binary, mode, "--root", root, *py_args, "--", report], root)
                else:
                    python = run([sys.executable, "-I", "-B", "-c", PROJECT, root, report], folder)
                    assert_equal([python.returncode, python.stderr.hex()], [0, ""])
                    assert_equal(read_json(python.stdout), projection_from_facts(native_facts, GROUPS))
                    go = run(go_args(binary, mode, root, report), root)
                check_go(go, mode, expected, native_facts, report, inventory, variant)
                results.append({"id": f"{label}__{variant.name}", "inventory": variant.layout,
                                "report_sha256": REPLAY.digest(report.read_bytes()),
                                "missing_oracles": list(expected.missing), "python": output_record(python, root, folder),
                                "go": output_record(go, root, folder)})
    return results


def compare_inventory(binary, work):
    work = work.resolve()
    work.mkdir()
    root = work / "authority"
    with reader.frozen_sources(root) as (owner, producer):
        inputs = REPLAY.MANIFEST["inputs"]
        native = REPLAY.source_bytes(inputs["ci5_dev"])
        release = REPLAY.source_bytes(inputs["release"])
        ctest_inventory = REPLAY.source_bytes(inputs["ci5_inventory"])
        canonical = (root / INVENTORY).read_bytes()
        assert_equal(REPLAY.digest(canonical), REPLAY.MANIFEST["sources"][INVENTORY.as_posix()])
        trials = list(inventory_trials(native, canonical)) + list(compound_trials(native))
        assert_equal(len({trial.name for trial in trials}), len(trials))
        results = []
        for trial in trials:
            try:
                results.append(observe_trial(binary, trial, work, root, canonical, owner, producer, ctest_inventory))
            except Exception as error:
                raise ValueError(f"{trial.name}: {error}") from error
        lazy = lazy_trials(binary, work, root, canonical, native, release, owner)
        assert_equal((root / INVENTORY).read_bytes(), canonical)
    return {"authority": REPLAY.MANIFEST["baseline_commit"], "candidate_binary_sha256": REPLAY.digest(binary.read_bytes()),
            "canonical_sha256": REPLAY.digest(canonical),
            "native_input": {**inputs["ci5_dev"], "sha256": REPLAY.digest(native)},
            "release_input": {**inputs["release"], "sha256": REPLAY.digest(release)},
            "producer_configuration": {**inputs["ci5_inventory"], "sha256": REPLAY.digest(ctest_inventory)},
            "inventory_and_precedence": results, "lazy": lazy}


def reject_inventory_mutant(binary, mutant, folder, report_bytes, missing):
    """Check the exact faulty result, then require the original comparator to reject it."""
    folder = folder.resolve()
    report = folder / "report.xml"
    report.write_bytes(report_bytes)
    inventory = folder / INVENTORY
    assert_equal(inventory.exists(), False)
    facts = reader.elementtree_facts(ET.parse(report))
    results = {}
    for mode in ("--policy", "--evidence"):
        baseline = run(go_args(binary, mode, folder, report), folder)
        check_go(baseline, mode, FAIL_CLOSED, facts, report, inventory, MISSING)
        faulty = run(go_args(mutant, mode, folder, report), folder)
        check_go(faulty, mode, Expected(missing=missing), facts, report, inventory, MISSING)
        try:
            check_go(faulty, mode, FAIL_CLOSED, facts, report, inventory, MISSING)
        except ValueError as error:
            if not str(error).startswith("value[0]:"):
                raise
            results[mode[2:]] = {**output_record(faulty, folder, folder), "rejected": str(error).splitlines()[0]}
        else:
            raise ValueError(f"surviving inventory mutation in {mode}")
    return {"input": "missing_file", "report_sha256": REPLAY.digest(report_bytes),
            "faulty_missing_oracles": list(missing), "outcome": "rejected", **results}
