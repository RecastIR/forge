"""Compare the shadow policy against frozen observations and independent controls."""

import argparse
from copy import deepcopy
from itertools import chain
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET

from controls import GROUP, lift_controls, policy_controls

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "junit-reader"))
import validate as reader
from validate import REPLAY, assert_equal, read_json
from inventory_controls import compare_inventory

ROOT = REPLAY.CHECKOUT
FROZEN = read_json((reader.CORPUS / "observations.json").read_bytes())
USAGE = {"cli_no_report": "one CTest JUnit report is required",
         "cli_invalid_suite": 'unknown suite "bogus"',
         "cli_regex_with_report": "--ctest-regex does not accept a report"}


def run(binary, *args):
    return subprocess.run([binary, *args], cwd=ROOT, timeout=30, capture_output=True, check=False)


def exact_cli(result, expected):
    assert_equal([result.returncode, result.stdout.hex(), result.stderr.hex()],
                 [expected["exit"], expected["stdout_hex"], expected["stderr_hex"]])


def diagnostic(result, status, kind, code, path=None, message=None):
    assert_equal([result.returncode, result.stdout.hex()], [status, ""])
    actual = read_json(result.stderr)
    expected = dict(schema_version=1, kind=kind, code=code)
    if path is not None:
        expected["path"] = str(path)
    if message is None:
        message = actual.get("message")
        if type(message) is not str or not message:
            raise ValueError("missing diagnostic message")
    assert_equal(actual, {**expected, "message": message})


def anonymous(result, path):
    index = next(i for i, c in enumerate(ET.parse(path).findall(".//testcase")) if "name" not in c.attrib)
    diagnostic(result, 1, "policy", "missing_name", path, f"testcase[{index}] is missing the 'name' attribute")


def compare_projection(binary, path, expected):
    result = run(binary, "--evidence", "--", path)
    if expected["ok"]:
        assert_equal([result.returncode, result.stderr.hex()], [0, ""])
        value = read_json(result.stdout)
        assert_equal(value, expected["value"])
        return dict(rows=len(value["cases"]), missing=value["missing_oracles"],
                    streams={k: list(sorted(value[k])) for k in ("behavior", "stderr")},
                    projection_sha256=REPLAY.digest(json.dumps(value, sort_keys=True).encode()))
    if expected["error_type"] == "KeyError":
        assert_equal(expected["error"], "'name'")
        anonymous(result, path)
        return {"diagnostic": "missing_name"}
    assert_equal(expected["error_type"], "ValueError")
    diagnostic(result, 1, "policy", "truncated", path, expected["error"])
    return {"diagnostic": expected["error"]}


def compare_frozen(binary, case, folder):
    name = case["id"]
    expected = FROZEN[name]
    result = {"id": name}
    if name in USAGE:
        diagnostic(run(binary, "--policy", *case["argv"]), 2, "invocation", "usage", message=USAGE[name])
        return {**result, "diagnostic": "usage"}
    if case.get("regex"):
        suite = name.split("_")[0]
        exact_cli(run(binary, "--policy", "--suite", suite, "--ctest-regex"), expected["cli_" + suite])
        return {**result, "filter_bytes": "exact"}
    path = REPLAY.prepare(case, folder)
    if name in reader.FAILURES:
        # D01 keeps the established parser diagnostic, including original byte offset.
        original = run(binary, "--", path)
        for mode in ("--policy", "--evidence"):
            rejection = run(binary, mode, "--", path)
            assert_equal([rejection.returncode, rejection.stdout.hex(), rejection.stderr.hex()],
                         [original.returncode, "", original.stderr.hex()])
        return {**result, "diagnostic": reader.FAILURES[name]}
    for key, observation in expected.items():
        if key == "projection":
            result.update(compare_projection(binary, path, observation))
        elif key == "producer":
            # The original and adapter replays independently checked this Python-only result.
            result["python_producer"] = observation["ok"]
        elif key in ("cli_native", "cli_release"):
            suite = key.removeprefix("cli_")
            exact_cli(run(binary, "--policy", "--suite", suite, "--", path), observation)
            result[key] = observation["exit"]
        else:
            raise ValueError(f"unexpected interface {key}")
    return result


def synthetic(binary, control, folder, owner, producer):
    path = folder / "report.xml"
    raw = ET.tostring(control.tree, encoding="utf-8").replace(b"\r", b"&#13;")
    path.write_bytes(raw)
    (folder / "required-tests.xml").write_bytes(raw)
    facts, problem = reader.candidate(binary, path)
    assert_equal(problem, None)
    tree = ET.parse(path)
    assert_equal(facts, reader.elementtree_facts(tree))

    # Independent expectations precede the three implementations. The Release
    # check uses a smaller selection, but evidence always uses the native one.
    required = owner.RELEASE_REQUIRED if control.suite == "release" else owner.REQUIRED
    expected_missing = [] if control.strict else list(control.missing)
    assert_equal(owner.missing_oracles(tree.findall(".//testcase"), required), expected_missing)
    cli = "cli_" + control.suite
    interfaces = {"projection": {}, "producer": {}, cli: {}}
    case = {"expect": interfaces}
    pinned = REPLAY.observe(case, folder)
    combined = reader.policy_results(case, folder, facts, owner, producer)
    if control.cli_error == "name":
        # Only the traceback's caller frames differ between the two Python paths.
        for observation in (pinned, combined):
            entry = observation[cli]
            assert_equal([entry["exit"], entry["stdout"], entry["stderr"].splitlines()[-1]],
                         [1, "", "KeyError: 'name'"])
        assert_equal({k: combined[k] for k in ("projection", "producer")},
                     {k: pinned[k] for k in ("projection", "producer")})
    else:
        assert_equal(combined, pinned)

    assert_equal(pinned["producer"]["ok"], control.producer)
    assert_equal(pinned[cli]["exit"], int(bool(control.cli_error or expected_missing)))
    projection = deepcopy(pinned["projection"])
    assert_equal(projection["ok"], not control.projection_error)
    if control.projection_error:
        assert_equal(projection["error"], "'name'" if control.projection_error == "name" else control.projection_error)
    elif control.suite == "native":
        assert_equal(projection["value"]["missing_oracles"], expected_missing)
    if control.cli_error and control.cli_error != "name":
        assert_equal(pinned[cli]["stderr"], "Could not validate mandatory CTest results: " + control.cli_error + "\n")

    if control.stream_value:
        field, text = control.stream_value
        assert_equal(projection["value"][field]["native"], text)
    go = run(binary, "--policy", "--suite", control.suite, "--", path)
    if control.strict:
        # Exactly one field differs from this successful frozen projection.
        projection["value"]["missing_oracles"] = [GROUP]
        exact_cli(go, FROZEN["lift_fixture_inspection_removed"]["cli_native"])
    elif control.cli_error == "name":
        anonymous(go, path)
    else:
        exact_cli(go, pinned[cli])
    observed = compare_projection(binary, path, projection)
    detail = {}
    if control.projection_error == "name":
        detail["python_projection_failure"] = pinned["projection"]
        if control.cli_error == "name":
            detail["python_cli_exception"] = pinned[cli]["stderr"].splitlines()[-1]
            detail["candidate_diagnostic"] = read_json(go.stderr)["message"]
    if control.strict:
        detail["python_selected_missing"] = expected_missing
        detail["completion_record"] = next(
            line for line in tree.find(f".//testcase[@name='{GROUP}']").findtext("system-out").splitlines()
            if line.startswith('lift record ["complete"'))
    return {**detail, "id": control.name, "input_sha256": REPLAY.digest(raw), "suite": control.suite,
            "selected_missing": list(control.missing), "python_exit": pinned[cli]["exit"],
            "candidate_exit": go.returncode, "python_producer": control.producer,
            "cli_error": control.cli_error, "projection_error": control.projection_error,
            "strict_fixture": control.strict, "projection_sha256": observed.get("projection_sha256")}


def retained(binary, folder, owner):
    results = []
    for item, data in reader.cpu2_reports():
        path = folder / "report.xml"
        path.write_bytes(data)
        suite = "release" if item["id"].endswith("release") else "native"
        cmd = ["--suite", suite, "--", path]
        pinned = run(sys.executable, "-B", owner.__file__, *cmd)
        for attempt in (pinned, run(binary, "--policy", *cmd)):
            assert_equal([attempt.returncode, attempt.stdout.hex(), attempt.stderr.hex()], [0, "", ""])
        projection = compare_projection(binary, path, reader.call_original(owner.junit_evidence, path))
        results.append({**item, "suite": suite, "cli_exit": 0, **projection})
    return results


def prior_results(binary):
    subprocess.run([sys.executable, "-I", "-B", HERE / "selections.py"], check=True)
    subprocess.run([sys.executable, "-B", reader.CORPUS / "replay.py", "--check-raw", "--self-test"], check=True)
    expected = read_json((reader.HERE / "equivalence.json").read_bytes())
    xml = read_json((reader.HERE / "xml-compatibility-controls.json").read_bytes())
    expected["xml_compatibility_controls"] = [{"id": item["id"], "disposition": "checked"} for item in xml]
    actual = reader.compare_all(binary)
    assert_equal(actual, expected)
    return {key: len(rows) for key, rows in actual.items() if isinstance(rows, list)}


def compare(binary, work):
    results = {"authority": REPLAY.MANIFEST["baseline_commit"], "prior": prior_results(binary),
               "frozen": [], "controls": []}
    with reader.frozen_sources(work / "authority") as (owner, producer):
        REPLAY.native_oracles, REPLAY.host_evidence = owner, producer
        for item in REPLAY.MANIFEST["cases"]:
            folder = work / item["id"]
            folder.mkdir()
            try:
                results["frozen"].append(compare_frozen(binary, item, folder))
            except Exception as error:
                raise ValueError(f"{item['id']}: {error}") from error

        folder = work / "controls"
        folder.mkdir()
        inputs = REPLAY.MANIFEST["inputs"]
        native = ET.fromstring(REPLAY.source_bytes(inputs["ci5_dev"]))
        release = ET.fromstring(REPLAY.source_bytes(inputs["release"]))
        (folder / "inventory.json").write_bytes(REPLAY.source_bytes(inputs["ci5_inventory"]))
        ids = set()
        for control in chain(policy_controls(native, release), lift_controls(native)):
            if control.name in ids:
                raise ValueError(f"duplicate control: {control.name}")
            ids.add(control.name)
            try:
                results["controls"].append(synthetic(binary, control, folder, owner, producer))
            except Exception as error:
                raise ValueError(f"{control.name}: {error}") from error
        results["a1_cpu2"] = retained(binary, folder, owner)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--record", type=Path)
    parser.add_argument("--inventory-record", type=Path)
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12) or sys.get_int_max_str_digits() != 4300:
        parser.error("use Python 3.12 with the default 4300-digit limit")
    with tempfile.TemporaryDirectory(prefix="forge-policy-") as temp:
        binary = args.binary.resolve()
        results = compare(binary, Path(temp))
        inventory = compare_inventory(binary, Path(temp) / "inventory")
    if args.record:
        args.record.write_text(json.dumps(results, indent=2) + "\n")
    if args.inventory_record:
        args.inventory_record.write_text(json.dumps(inventory, indent=2) + "\n")
    checked = sum("disposition" not in trial for trial in inventory["inventory_and_precedence"])
    print(f"{checked}/{len(inventory['inventory_and_precedence'])} inventory and precedence controls, "
          f"{len(inventory['lazy'])} lazy controls matched declared outcomes")
    print(f"{len(results['frozen'])} frozen, {len(results['controls'])} additional, "
          f"{len(results['a1_cpu2'])} retained reports matched declared outcomes")
