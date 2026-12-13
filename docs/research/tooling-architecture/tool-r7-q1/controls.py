"""Extra local controls on the corrected producer. Only a sleeping CTest."""
import copy
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

source = Path.cwd()
sys.path.insert(0, str(source / "tools"))
sys.path.insert(0, str(source / "tests/integration"))
from test_trial_owner import Script, events
import trial_evidence as reader

spec = importlib.util.spec_from_file_location("qualification", source / "tools/qualify-native-ctest.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def mini(root):
    build, trial = root / "dev", root / "evidence"
    build.mkdir()
    trial.mkdir()
    (build / "CTestTestfile.cmake").write_text('add_test(mini "/bin/sleep" "0.55")\n')
    plan = dict(schema=reader.SCHEMA, build=str(build), preset="dev", rounds=[[1]])
    key = runner.binding(plan, trial, 1, 1)
    with runner.Stops() as stops:
        data, receipt = runner.run_ctest(build, trial, key, stops)
    assert data == runner.read_json(trial / "resources.json")
    assert receipt == runner.read_json(trial / "retirement.json")
    outcome = reader.validate_resources(data, receipt, key)
    row = receipt["owner"]
    assert outcome.retired and not outcome.forced and outcome.code == 0
    assert data["disposition"] == "partial" and data["guest"] == "unconfirmed"
    assert reader.samples(trial, data, row["execution_ns"], outcome.pid)
    assert b"100% tests passed" in (trial / "ctest.log").read_bytes()
    return dict(receipt=receipt, samples=data["process_samples"], peak_kib=data["peak_rss"]["rss_kib"],
                shutdown_ns=data["shutdown_ns"], disposition=data["disposition"], guest=data["guest"],
                replayed_samples=True, trace=runner.digest(trial / "processes.jsonl.gz"))


def configuration(root):
    text = Path("tests/CMakeLists.txt").read_text()
    block = text[text.index("# Nested ordinary builds"):text.index("set(fixtures ", text.index("# Nested ordinary builds"))]
    names = ["build_config", "build_provisioning", "cpp_style", "guest_process_managed"]
    project = "cmake_minimum_required(VERSION 3.24)\nproject(Mini NONE)\nenable_testing()\n"
    for name in names:
        project += f'add_test(NAME {name} COMMAND "/usr/bin/true")\n'
    (root / "CMakeLists.txt").write_text(project + block)
    results = {}
    for mode in ("ordinary", "managed", "trial"):
        build = root / mode
        build.mkdir()
        if mode == "managed":
            (build / ".forge-ctest-managed").touch()
        env = os.environ | {"FORGE_QUALIFICATION_TRIAL": "1" if mode == "trial" else ""}
        subprocess.run(["cmake", "-S", root, "-B", build], check=True, env=env, stdout=subprocess.DEVNULL, timeout=10)
        tests = json.loads(subprocess.check_output(["ctest", "--test-dir", build, "--show-only=json-v1"],
                                                    timeout=10))["tests"]
        observed = results[mode] = {}
        for test in tests:
            observed[test["name"]] = [p["value"] for p in test["properties"] if p["name"] == "ENVIRONMENT"]
        expected = [["FORGE_MEMORY_EVENT_EVIDENCE=", "FORGE_MEMORY_EVENT_CONFIGURATION="]]
        assert observed == {name: [] if mode == "ordinary" or name == names[-1] else expected for name in names}
    return dict(block_sha256=sha256(block.encode()).hexdigest(), environments=results)


def refuse(error):
    def fail(*args):
        raise error
    return fail


def negative():
    rows = {}
    with patch.object(os, "killpg", side_effect=AssertionError("no kernel signal")):
        for label in ("lost", "changed", "absent", "gone", "permission"):
            child = Script(0)
            if label == "lost":
                child.on_observe = lambda: (_ for _ in ()).throw(ChildProcessError("lost"))
            if label in ("changed", "gone"):
                child.on_observe = iter((0, 7 if label == "changed" else None)).__next__
            if label == "absent":
                child.absent = refuse(PermissionError("absence"))
            if label == "permission":
                child.group.append(43)
                child.send = refuse(PermissionError("signal"))
            row = child.run()
            assert not reader.replay(row).retired and not child.calls
            rows[label] = row
    good = Script(0).run()
    diagnostics = {}

    def reject(label, row):
        try:
            reader.replay(row)
        except ValueError as error:
            diagnostics[label] = str(error)
            return
        raise AssertionError(label)

    for index, op in enumerate(events(good)):
        bad = copy.deepcopy(good)
        bad["events"].pop(index)
        reject("missing_" + op, bad)
    for op in ("term", "kill", "reap"):
        bad = copy.deepcopy(good)
        bad["events"].insert(-2, [0, op, 0 if op == "reap" else None])
        reject("post_reap_" + op, bad)
    for label, value in (("changed", 7), ("gone", None)):
        bad = copy.deepcopy(good)
        bad["events"][3][2] = value
        reject(label, bad)
    for name, row in rows.items():
        reject("false_success_" + name, row | {"retired": True})
    return dict(failed=rows, natural=good, rejected=diagnostics)


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder).resolve()
    print(json.dumps(dict(sandbox=mini(root), nested=configuration(root), scripted=negative()),
                     sort_keys=True, indent=2))
