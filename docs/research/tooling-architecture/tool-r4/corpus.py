"""Differential completed-report replay. The incumbent owns all ordinary expectations."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "tool-r1"))
from inputs import cases, current, run, frozen

MAIN = Path(os.environ["I"]).resolve()
WORKER_ROOT = Path(os.environ.get("W", ROOT)).resolve()
ROLES = ("guest_process", "guest_process_managed")
PREFIX = "process record "
ID = "137e807786a8c94cd017415fd80c4fbf3cadbdb3"


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def expanded(xml, inventory):
    """Mutate only independent copies of the authenticated Dev observations."""
    def variant(label, change, ok=False):
        doc = ET.fromstring(xml)
        tests = json.loads(inventory)["tests"]
        by_name = {r["name"]: r for r in tests}
        process = current.testcase(doc, ROLES[0])
        stream = process.find("system-out")
        change(doc, tests, by_name, process, stream)
        return label, ET.tostring(doc), json.dumps({"tests": tests}).encode(), int(not ok)

    for name, value in [
        ("start_ns", True), ("start_ns", None), ("start_ns", 1.0), ("end_ns", 0),
        ("run", ""), ("run", 42), ("command", None), ("artifact", "A" * 64),
        ("preset", False), ("additional", "field"),
    ]:
        yield variant(f"terminal-{name}-{value}", lambda d, t, b, p, s: current.edit_receipt(p, **{name: value}))

    for label in ("method", "terminal", "repeat", "malformed", "reordered", "missing-key",
                  "duplicate-key", "summary-digest", "method-count", "method-order", "unicode-lines"):
        def edit(d, t, b, p, stream):
            lines = stream.text.splitlines()
            slots = [i for i, line in enumerate(lines) if line.startswith(PREFIX)]
            first, passed, last = slots[0], slots[1], slots[-1]
            if label == "repeat":
                lines.append(lines[last])
            elif label == "malformed":
                lines[passed] = PREFIX + "["
            elif label == "reordered":
                lines[passed], lines[slots[2]] = lines[slots[2]], lines[passed]
            elif label == "duplicate-key":
                lines[last] = lines[last].replace("{", '{"r\\u0075n":"x",', 1)
            elif label != "unicode-lines":
                slot = first if label == "method-order" else last if label in ("terminal", "missing-key") else passed
                record = json.loads(lines[slot][len(PREFIX):])
                if label in ("method", "terminal"):
                    record[0] = "omitted"
                elif label == "method-order":
                    record[2].reverse()
                elif label == "missing-key":
                    del record[3]["artifact"]
                elif label == "method-count":
                    record[2]["calls"] = True
                else:
                    record[2]["sha256"] = "0" * 64
                lines[slot] = PREFIX + json.dumps(record)
            stream.text = ("\u2028" if label == "unicode-lines" else "\n").join(lines) + "\n"
        yield variant(label, edit, label == "unicode-lines")

    for value, ok in (("95", True), ("95.000001", False), ("75.001", True),
                      ("NaN", False), ("Inf", False), ("0", False), ("-1", False),
                      ("9_4", True), (" ７５ ", True), ("\U00010d47\U00010d45", False)):
        yield variant("seconds-" + value, lambda d, t, b, p, s: p.set("time", value), ok)

    def intervals(d, t, b, p, s):
        start = 10**36
        p.set("time", "95")
        managed = current.testcase(d, ROLES[1])
        managed.set("time", "65")
        current.edit_receipt(p, start_ns=start, end_ns=start + 95010000000 + delta)
        current.edit_receipt(managed, start_ns=start + 95010000000, end_ns=start + 96010000000)
    for delta in (-1, 0, 1):
        yield variant(f"huge-touching-{delta}", intervals, delta <= 0)

    for label in ("mixed", "mixed-alias", "mixed-truncation", "split-stderr", "late-stderr",
                  "error-marker", "empty-name", "lift", "double-missing"):
        def edit(d, tests, by, p, s):
            cli = current.testcase(d, "cli")
            if label.startswith("mixed"):
                ET.SubElement(cli, "failure")
                if label == "mixed-alias":
                    ET.SubElement(d, "testcase", name="guest_process_extra", status="run")
                else:
                    s.text = ""
                if label == "mixed-truncation":
                    ET.SubElement(cli, "system-err").text = current.TRUNCATED
                    ET.SubElement(p, "system-out").text = current.TRUNCATED
            elif label.endswith("-stderr"):
                cut = 21 if label == "split-stderr" else 0
                ET.SubElement(cli, "system-err").text = "before" + current.TRUNCATED[:cut]
                ET.SubElement(cli, "system-out").text = "intervening"
                ET.SubElement(cli, "system-err").text = current.TRUNCATED[cut:]
            elif label == "error-marker":
                ET.SubElement(cli, "error")
            elif label == "empty-name":
                cli.set("name", "")
            elif label == "lift":
                current.testcase(d, "lift_general").find("system-out").text = ""
            else:
                for name in ("cli", "workspace_reference"):
                    current.testcase(d, name).set("status", "notrun")
        yield variant(label, edit)

    for label in ("duplicate-config", "extra-config", "fixture", "dependency", "alias",
                  "timeout", "float-timeout", "nan-timeout", "inf-timeout", "skip-code", "working-dir", "lift-lock",
                  "null-config", "absent-config", "null-command", "sdk", "architecture",
                  "unicode-command", "lexical", "product", "foreign-run"):
        def edit(d, tests, by, p, s):
            row = by[ROLES[0]]
            props = {p["name"]: p for p in row["properties"]}
            if label == "duplicate-config":
                tests.append(deepcopy(row))
            elif label == "extra-config":
                tests.append({"name": "extra"})
            elif label == "fixture":
                by["fixtures"]["command"][4] = "--wrong"
            elif label == "alias":
                by["cli"]["command"].append("other/test_process.py")
            elif label == "lift-lock":
                next(p for p in by["lift_general"]["properties"] if p["name"] == "RESOURCE_LOCK")["value"] = []
            elif label == "null-config":
                row["config"] = None
            elif label == "absent-config":
                row.pop("config", None)
            elif label == "null-command":
                by["cli"]["command"] = None
            elif label in ("unicode-command", "lexical"):
                launcher = '/tmp/測試 Γ 😀 & <π> "x"/python' if label == "unicode-command" else "/tmp/a/../b//python"
                by["fixtures"]["command"][0] = launcher
                for role in ROLES:
                    by[role]["command"][0] = launcher
                    current.edit_receipt(current.testcase(d, role), command=digest(by[role]["command"]))
            elif label in ("sdk", "architecture", "product"):
                row["command"][{"sdk": 14, "architecture": -1, "product": 4}[label]] = "different"
            elif label == "foreign-run":
                for role in ROLES:
                    current.edit_receipt(current.testcase(d, role), run="other")
            else:
                key, value = {"timeout": ("TIMEOUT", 96), "nan-timeout": ("TIMEOUT", float("nan")),
                              "inf-timeout": ("TIMEOUT", float("inf")), "float-timeout": ("TIMEOUT", 95.0),
                              "dependency": ("DEPENDS", []), "skip-code": ("SKIP_RETURN_CODE", True),
                              "working-dir": ("WORKING_DIRECTORY", "/elsewhere")}[label]
                props[key]["value"] = value
        yield variant(label, edit, label in ("float-timeout", "absent-config", "unicode-command", "lexical"))
    for digits in (4299, 4300, 4301):
        for sign in (b"", b"-"):
            value = sign + b"1" * digits
            data = b'{"ignored":' + value + b"," + inventory.lstrip()[1:]
            yield f"integer-{sign.decode()}{digits}", xml, data, int(digits > 4300)

    def negative_zero(d, t, b, p, stream):
        token = '"test_writable_code_is_not_emitted",{"subtests":3,"batches":0'
        assert stream.text.count(token) == 1
        stream.text = stream.text.replace(token, token[:-1] + "-0")
    yield variant("method-negative-zero", negative_zero, True)
    for label, body in (("duplicate-json", b'{"tests":[],"tests":[]}'), ("no-tests", b"{}"),
                        ("bad-json", b'{"tests":[')):
        yield label, xml, body, 1


def prepare(tmp):
    assert current.git("rev-parse", ID).decode().strip() == ID
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=MAIN).decode().strip() == ID
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", "tests/integration", "tools/native_oracles.py"],
                   cwd=MAIN, check=True)
    producer = frozen["producer"]
    assert current.git("rev-parse", producer["tested_revision"] + "^{tree}").decode().strip() == producer["tested_tree"]
    for path in ("tools/native_oracles.py", "tests/integration/process-inventory.json",
                 "tests/integration/process_inventory.py", "tests/integration/lift-inventory.json",
                 "tests/integration/lift_inventory.py"):
        assert (MAIN / path).read_bytes() == current.git("show", producer["tested_revision"] + ":" + path)
    original = list(cases(tmp))
    assert len(original) == 54 and sum(row["python_exit"] != row["shadow_exit"] for row, _ in original) == 38
    yield from original
    dev = next(p for r, p in original if r["preset"] == "dev" and r["case"] == "original")
    for name, xml, config, status in expanded(dev.read_bytes(), dev.with_name(current.INVENTORY).read_bytes()):
        folder = tmp / ("extra-" + name)
        folder.mkdir()
        (folder / current.INVENTORY).write_bytes(config)
        (folder / current.REPORT).write_bytes(xml)
        yield dict(preset="dev", case=name, python_exit=status), folder / current.REPORT


def commands(prefix, row, path):
    preset = row["preset"]
    return ([sys.executable, "-IB", MAIN / current.ORACLE, "--preset", preset, "--suite",
             "release" if preset == "release" else "native", path],
            [*prefix, "--admit", "--preset", preset, "--run-id", run, "--inventory",
             path.with_name(current.INVENTORY), "--", path])


def invoke(command, note, cwd):
    if not note.is_dir():
        note.write_bytes(b"existing\n")
    proc = subprocess.run(command, cwd=cwd, capture_output=True, timeout=30,
                          env=os.environ | {"GITHUB_STEP_SUMMARY": str(note), "FORGE_TEST_RUN_ID": run})
    return proc.returncode, proc.stdout, proc.stderr, None if note.is_dir() else note.read_bytes()


def compare(prefix, prepared, tmp):
    results = []
    for row, path in prepared:
        py, go = commands(prefix, row, path)
        note = tmp / "note"
        ref = invoke(py, note, MAIN)
        got = invoke(go, note, WORKER_ROOT)
        if ref != got or ref[0] != row["python_exit"] or ref[1]:
            raise ValueError((row["case"], row["python_exit"], ref, got))
        if "python_stderr" in row:
            assert ref[2] == row["python_stderr"].encode()
        results.append(dict(preset=row["preset"], case=row["case"], status=ref[0],
                            xml=current.digest(path.read_bytes()), inventory=current.digest(path.with_name(current.INVENTORY).read_bytes()),
                            stdout=ref[1].decode(), stderr=ref[2].decode(), summary=ref[3].decode()))
    errors = []
    for row, path in prepared[:2]:
        py, go = commands(prefix, row, path)
        ref, got = invoke(py, tmp, MAIN), invoke(go, tmp, WORKER_ROOT)
        assert ref[0] == 1 and ref[1] == b"" and ref[3] is None
        # Drop only traceback headers and their indented interpreter frames.
        semantic = b"".join(line for line in ref[2].splitlines(keepends=True)
                            if not line.startswith((b"Traceback (most recent call last):", b"  ")))
        assert got == (1, b"", semantic, None), (ref, got)
        errors.append(dict(case=row["case"], python=ref[2].decode(), go=got[2].decode(), status=1))
    return dict(main=ID, original=54, former_discrepancies=38, additional=len(results)-54,
                results=results, summary_failures=errors)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        tmp = Path(root).resolve()
        data = compare(sys.argv[2:], list(prepare(tmp)), tmp)
        Path(sys.argv[1]).write_text(json.dumps(data, indent=1) + "\n")
        print(len(data["results"]), "exact observations and", len(data["summary_failures"]), "summary failures")
