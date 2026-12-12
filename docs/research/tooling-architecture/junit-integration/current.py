"""Compare the authoritative A1.EXEC.1 gate and candidate using the same report bytes."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = "8ad875fa00ec1c9030191f0a828325993e09a683"
EVIDENCE = ROOT / "docs/research/compilation-validation/ci6c3"
REPORT = "required-tests.xml"
INVENTORY = "inventory.json"
ORACLE = "tools/native_oracles.py"
TRUNCATED = "[This part of the test output was removed since it exceeds the threshold of 1024 bytes.]"


def same(actual, expected):
    if actual != expected:
        raise ValueError(f"got {actual!r}, expected {expected!r}")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def digest(data):
    return sha256(data).hexdigest()


def archive(work):
    # Hash the complete source, then read only identified regular members.
    info = json.loads((EVIDENCE / "archive.json").read_bytes())
    combined = sha256()
    path = work / "archive.tar.xz"
    with path.open("wb") as output:
        for part in info["parts"]:
            data = (EVIDENCE / part["path"]).read_bytes()
            same((len(data), digest(data)), (part["bytes"], part["sha256"]))
            combined.update(data)
            output.write(data)
    same(combined.hexdigest(), info["sha256"])
    folders = dict(dev="artifacts/native-timings-dev-a1", sanitize="artifacts/native-timings-sanitize-a1",
                   release="artifacts/diagnostics-presets-a1/forge/forge/build/release")
    wanted = {f"{folder}/{name}" for folder in folders.values() for name in (INVENTORY, REPORT)}
    saved = {}
    with tarfile.open(path, "r|xz") as stream:
        for member in stream:
            key = member.name.removeprefix("./")
            if key in wanted or key == "files.sha256":
                if not member.isfile() or key in saved:
                    raise ValueError(key)
                saved[key] = stream.extractfile(member).read()
    hashes = {}
    for line in saved.pop("files.sha256").decode().splitlines():
        value, name = line.split(maxsplit=1)
        name = name.removeprefix("./")
        if name in hashes:
            raise ValueError(name)
        hashes[name] = value
    same(set(saved), wanted)
    for key, data in saved.items():
        same(digest(data), hashes[key])
    return info["sha256"], {role: (saved[folder + "/" + REPORT], saved[folder + "/" + INVENTORY])
                            for role, folder in folders.items()}


def testcase(tree, name):
    case, = tree.findall(f".//testcase[@name='{name}']")
    return case


def receipt(case):
    line = case.findtext("system-out").splitlines()[-1]
    return json.loads(line.removeprefix("process record "))[3]


def edit_receipt(case, **fields):
    output = case.find("system-out")
    prefix, line = output.text.rstrip("\n").rsplit("\n", 1)
    terminal = json.loads(line.removeprefix("process record "))
    terminal[3].update(fields)
    output.text = prefix + "\nprocess record " + json.dumps(terminal) + "\n"


def controls(role, xml, inventory):
    # (id, XML, inventory, expected Python exit, expected shadow exit, diagnostic fragment)
    yield "original", xml, inventory, 0, 0, "guest_process"
    tree = ET.fromstring(xml)
    same(len(tree.findall(".//testcase")), 7 if role == "release" else 89)
    config = json.loads(inventory)
    same(len(config["tests"]), 7 if role == "release" else 89)
    if role == "sanitize":
        # Reject a Dev command reused under the Sanitize preset.
        command = next(row["command"] for row in config["tests"] if row["name"] == "guest_process")
        command.remove("-fsanitize=address,undefined")
        yield "missing_sanitizer", xml, json.dumps(config).encode(), 1, 0, "wrong native CTest command"
        return
    for defect in ("output_missing", "receipt_tail", "wrong_run", "wrong_command", "wrong_preset",
                   "duration", "interval", "second_stdout", "second_stderr", "late_truncation",
                   "split_truncation", "truncated_stdout", "truncated_stderr", "configured_command",
                   "configured_lock", "missing_configuration", "extra_observation", "mandatory_failure",
                   "mandatory_duplicate", "mandatory_skip"):
        report = deepcopy(tree)
        tests = deepcopy(config)
        owner = testcase(report, "guest_process")
        stream = owner.find("system-out")
        command = next(row for row in tests["tests"] if row["name"] == "guest_process")
        expected = 0
        message = "guest_process"
        if defect == "output_missing":
            owner.remove(stream)
        elif defect == "receipt_tail":
            stream.text = stream.text.rstrip("\n")
        elif defect.startswith("wrong_"):
            field = defect.removeprefix("wrong_")
            edit_receipt(owner, **{field: {"run": "different", "preset": "sanitize", "command": "0" * 64}[field]})
            message = "wrong process producer" if field == "command" or (field == "run" and role == "release") else "guest_process"
        elif defect == "duration":
            owner.set("time", "95.001")
        elif defect == "interval":
            edit_receipt(owner, end_ns=receipt(owner)["start_ns"])
        elif defect == "second_stdout":
            ET.SubElement(owner, "system-out").text = "extra"
        elif defect == "second_stderr":
            while len(owner.findall("system-err")) < 2:
                ET.SubElement(owner, "system-err").text = "extra"
        elif "truncat" in defect:
            target = testcase(report, "cli")
            element = "system-err" if defect == "truncated_stderr" else "system-out"
            for child in target.findall(element):
                target.remove(child)
            if defect in ("late_truncation", "split_truncation"):
                cut = 0 if defect == "late_truncation" else 26
                ET.SubElement(target, element).text = "previous" + TRUNCATED[:cut]
                ET.SubElement(target, element).text = TRUNCATED[cut:]
            else:
                ET.SubElement(target, element).text = TRUNCATED
                expected = 1
            message = "truncated CTest " + element
        elif defect == "configured_command":
            command["command"][3] = "--group=other"
            message = "wrong native CTest command"
        elif defect == "configured_lock":
            next(p for p in command["properties"] if p["name"] == "RESOURCE_LOCK")["value"] = ["other"]
            message = "invalid scheduling"
        elif defect == "missing_configuration":
            tests["tests"].remove(command)
            message = "configured CTest inventory differs"
        elif defect == "extra_observation":
            ET.SubElement(report, "testcase", name="extra", status="run")
            message = "incomplete configured CTest suite"
        else:
            expected = 1
            if defect == "mandatory_duplicate":
                report.append(deepcopy(owner))
            else:
                ET.SubElement(owner, "failure" if defect == "mandatory_failure" else "skipped")
        yield defect, ET.tostring(report), json.dumps(tests).encode(), 1, expected, message

    if role == "dev":
        for name in ("workspace_observations", "workspace_reference", "guest_process_managed",
                     "entry_lifecycle_evidence"):
            report = deepcopy(tree)
            case = testcase(report, name)
            next(row for row in report.iter() if case in row).remove(case)
            mandatory = name != "entry_lifecycle_evidence"
            yield "missing_" + name, ET.tostring(report), inventory, 1, int(mandatory), (
                name if mandatory else "incomplete configured CTest suite")
            if not mandatory:
                tests = [row for row in config["tests"] if row["name"] != name]
                yield "missing_from_both", ET.tostring(report), json.dumps({"tests": tests}).encode(), 1, 0, (
                    "configured CTest inventory differs")
        for defect in ("skipped", "failure", "duplicate"):
            report = deepcopy(tree)
            optional = testcase(report, "entry_lifecycle_evidence")
            if defect == "duplicate":
                report.append(deepcopy(optional))
            else:
                ET.SubElement(optional, defect)
            yield "nonmandatory_" + defect, ET.tostring(report), inventory, 1, 0, "incomplete configured CTest suite"
        report = deepcopy(tree)
        start = receipt(testcase(report, "guest_process"))["start_ns"]
        edit_receipt(testcase(report, "guest_process_managed"), start_ns=start, end_ns=start + 1)
        yield "overlap", ET.tostring(report), inventory, 1, 0, "guest_process"
        report = deepcopy(tree)
        testcase(report, "guest_process_managed").set("time", "65.001")
        yield "managed_watchdog", ET.tostring(report), inventory, 1, 0, "guest_process"


def parser_facts(command, work, xml):
    # Freeze the accepted facts-only shape separately from gate acceptance.
    result = subprocess.run([*command, "--", REPORT], cwd=work, capture_output=True, timeout=30)
    same((result.returncode, result.stderr), (0, b""))
    rows = []
    repeated = []
    for case in ET.fromstring(xml).findall(".//testcase"):
        row = dict(attributes=case.attrib, system_out=case.findtext("system-out"),
                   system_err=case.findtext("system-err"))
        row.update({key: case.find(key) is not None for key in ("failure", "skipped", "error")})
        rows.append(row)
        for stream in ("system-out", "system-err"):
            count = len(case.findall(stream))
            if count > 1:
                repeated.append([case.get("name"), stream, count])
    same(json.loads(result.stdout), dict(schema_version=1, cases=rows))
    return repeated


def lazy_checks(work, pinned, command, reports, env):
    """Revisit the seven lazy operations on each unavailable inventory layout."""
    candidate = work / "candidate"
    inventory = Path("tests/integration/lift-inventory.json")
    for name in (ORACLE, "tests/integration/lift_inventory.py", "tests/integration/ctest_selections.py",
                 "tests/integration/process_inventory.py", "tests/integration/process-inventory.json",
                 "tools/ctest-junit/selections.json"):
        (candidate / name).parent.mkdir(parents=True, exist_ok=True)
        (candidate / name).write_bytes((ROOT / name).read_bytes())
    (pinned / inventory).unlink()  # Only the isolated baseline copy.
    native = reports["dev"][0]
    tree = ET.fromstring(native)
    groups = json.loads((candidate / "tools/ctest-junit/selections.json").read_bytes())["lift_groups"]
    for name in groups:
        case = testcase(tree, name)
        next(parent for parent in tree.iter() if case in parent).remove(case)

    def invoke(*args):
        result = subprocess.run(args, cwd=work, env=env, capture_output=True, timeout=10)
        return result.returncode, result.stdout, result.stderr

    def python(*args):
        original, current = [invoke(sys.executable, "-I", "-B", source / ORACLE, *args)
                             for source in (pinned, candidate)]
        same(current, original)
        return current

    def go(*args):
        return invoke(*command, "--policy", "--root", candidate, *args)

    checks = []
    for layout in ("missing", "fifo"):
        if layout == "fifo":
            for source in (pinned, candidate):
                os.mkfifo(source / inventory)
        for suite in ("native", "release"):
            args = ("--suite", suite, "--ctest-regex")
            expected = python(*args)
            same((expected[0], expected[2]), (0, b""))
            same(go(*args), expected)
            checks.append([layout, suite + "_filter"])
        (work / REPORT).write_bytes(native)
        parser_facts(command, work, native)
        checks.append([layout, "facts"])
        for role, status in (("release", 0), ("dev", 1)):
            (work / REPORT).write_bytes(reports[role][0])
            args = ("--suite", "release", REPORT)
            code, out, err = python(*args)
            same((code, out), (status, b""))
            same(b"guest_process" in err, True)
            same(b"Native CTest incomplete" in err, bool(status))
            same(go(*args), (0, b"", b""))
            checks.append([layout, "release_on_" + role, code, 0])
        (work / REPORT).write_bytes(ET.tostring(tree))
        for code, out, err in (python(REPORT), go(REPORT)):
            same((code, out), (1, b""))
            same(", ".join(groups).encode() in err, True)
        checks.append([layout, "native_without_lifts"])
        script = ("import json, sys; sys.path.insert(0, sys.argv[1]); import native_oracles; "
                  "print(json.dumps(native_oracles.junit_evidence(sys.argv[2])))")
        projections = [invoke(sys.executable, "-I", "-B", "-c", script, source / "tools", REPORT)
                       for source in (pinned, candidate)]
        projections.append(invoke(*command, "--evidence", "--root", candidate, REPORT))
        for code, out, err in projections:
            same((code, err), (0, b""))
            same(json.loads(out)["missing_oracles"], groups)
            same(json.loads(out), json.loads(projections[0][1]))
        checks.append([layout, "evidence_without_lifts"])
    return checks


def compare(work, session):
    for file in ("archive.json", "attempt-2/closure.json"):
        same((EVIDENCE / file).read_bytes(), git("show", f"{BASE}:{(EVIDENCE / file).relative_to(ROOT)}"))
    closure = json.loads((EVIDENCE / "attempt-2/closure.json").read_bytes())
    identity = closure["identities"]
    producer = identity["tested_revision"]
    same(git("rev-parse", producer + "^{tree}").decode().strip(), identity["tested_tree"])
    pinned = work / "pinned"
    for path in (ORACLE, "tests/integration/lift_inventory.py", "tests/integration/lift-inventory.json",
                 "tests/integration/process_inventory.py", "tests/integration/process-inventory.json"):
        source = git("show", f"{BASE}:{path}")
        same(digest(source), digest(git("show", f"{producer}:{path}")))
        (pinned / path).parent.mkdir(parents=True, exist_ok=True)
        (pinned / path).write_bytes(source)
    checksum, reports = archive(work)
    binary = json.loads(session.read_bytes())["executable"]["path"]
    command = [ROOT / "tools/build-ctest-junit.sh", "run", "--receipt", session, "--executable", binary, "--"]
    summary = work / "summary"
    env = dict(os.environ, FORGE_TEST_RUN_ID=identity["run_id"], GITHUB_STEP_SUMMARY=str(summary))
    rows = []
    for role, inputs in reports.items():
        suite = "release" if role == "release" else "native"
        for case, xml, inventory, python_status, go_status, fragment in controls(role, *inputs):
            (work / REPORT).write_bytes(xml)
            (work / INVENTORY).write_bytes(inventory)
            results = []
            for source in (pinned, ROOT):
                summary.write_bytes(b"")
                result = subprocess.run([sys.executable, "-I", "-B", source / ORACLE,
                                         "--suite", suite, "--preset", role, REPORT],
                                        cwd=work, env=env, capture_output=True, timeout=30)
                same(summary.read_bytes(), result.stderr.splitlines(keepends=True)[0])
                results.append((result.returncode, result.stdout, result.stderr))
            same(results[0], results[1])
            same(results[0][:2], (python_status, b""))
            diagnostic = results[0][2].decode()
            if fragment not in diagnostic or ("Native CTest incomplete" in diagnostic) != bool(python_status):
                raise ValueError((role, case, diagnostic))
            repeated = parser_facts(command, work, xml)
            child = subprocess.run([*command, "--policy", "--root", ROOT, "--suite", suite, "--", REPORT],
                                   cwd=work, env=env, capture_output=True, timeout=30)
            same((child.returncode, child.stdout), (go_status, b""))
            if go_status:
                if fragment.encode() not in child.stderr or b"tools-ctest-junit" in child.stderr:
                    raise ValueError((role, case, child.stderr))
            else:
                same(child.stderr, b"")
            rows.append(dict(preset=role, case=case, xml_sha256=digest(xml), inventory_sha256=digest(inventory),
                             repeated_streams=repeated, python_exit=python_status, python_stderr=diagnostic,
                             shadow_exit=go_status, shadow_stderr=child.stderr.decode()))
    return dict(base=BASE, producer=identity, archive_sha256=checksum, aggregate=closure["attempt_2_gate_run_id"],
                authority="Python", observations=rows, lazy=lazy_checks(work, pinned, command, reports, env))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--record", type=Path, help="write a separate candidate record for review")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        result = compare(Path(temp), args.receipt.resolve())
    data = (json.dumps(result, indent=2) + "\n").encode()
    if args.record:
        args.record.write_bytes(data)
    else:
        same(digest(data), digest((HERE / "current.json").read_bytes()))
    rows = result["observations"]
    print(len(rows), "Python matches,", sum(row["python_exit"] != row["shadow_exit"] for row in rows),
          "shadow status differences")
