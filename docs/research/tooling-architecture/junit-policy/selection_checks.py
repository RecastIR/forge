"""Compare the live selection against integrated source and exercise isolated consumers."""

import argparse
from base64 import b64decode
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "junit-reader"))
from inventory_controls import INVENTORY, lazy_trials, reader, REPLAY
from validate import assert_equal

ROOT = REPLAY.CHECKOUT
INCUMBENT = "cd3a0bbe59dfc94000d8213194b713c0bbe07333"
PYTHON = ("tools/native_oracles.py", "tests/integration/lift_inventory.py")
LOADER = "tests/integration/ctest_selections.py"
SELECTIONS = "tools/ctest-junit/selections.json"
FIELDS = ("native", "release", "behavior", "lift_groups")
DUMP = """\
import json, sys
sys.path.insert(0, sys.argv[1])
from native_oracles import REQUIRED, RELEASE_REQUIRED, BEHAVIOR_TESTS, GROUPS
print(json.dumps([REQUIRED, RELEASE_REQUIRED, BEHAVIOR_TESTS, GROUPS]))
"""


def run(*args, cwd, check=True):
    return subprocess.run(args, cwd=cwd, timeout=30, capture_output=True, check=check)


def install(root, path, data):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def install_python(root):
    for path in (*PYTHON, LOADER, SELECTIONS):
        install(root, path, (ROOT / path).read_bytes())


def ordered(root, work):
    return json.loads(run(sys.executable, "-I", "-B", "-c", DUMP, root / "tools", cwd=work).stdout)


def compare_order(expected, actual):
    if actual != expected:
        raise ValueError("ordered CTest selection differs from integrated incumbent")


def verify_provenance(binary, candidate=ROOT):
    with tempfile.TemporaryDirectory(prefix="forge-selections-") as temp:
        work = Path(temp)
        incumbent = work / "incumbent"
        for path in PYTHON:
            install(incumbent, path, REPLAY.git_source(INCUMBENT, path))
        expected = ordered(incumbent, work)
        compare_order(expected, ordered(candidate, work))
        data = json.loads((candidate / SELECTIONS).read_bytes())
        compare_order(expected, [data[field] for field in FIELDS])

        filters = {}
        for suite in ("native", "release"):
            args = ("--suite", suite, "--ctest-regex")
            output = run(sys.executable, "-I", "-B", incumbent / PYTHON[0], *args, cwd=work).stdout
            assert_equal(output.count(b"\n"), 1)
            assert_equal(output[-1:], b"\n")
            for result in (run(sys.executable, "-I", "-B", candidate / PYTHON[0], *args, cwd=work),
                           run(binary, "--policy", *args, cwd=work)):
                assert_equal((result.stdout, result.stderr), (output, b""))
            filters[suite] = output
    return dict(zip(FIELDS, expected)), filters


def loader_controls(root, work):
    fixture = json.loads((ROOT / "tools/ctest-junit/testdata/selection-controls.json").read_bytes())
    code = """\
import json, sys
sys.path.insert(0, sys.argv[1])
from ctest_selections import _decode
try:
    result = _decode(sys.stdin.buffer.read())
except ValueError as error:
    sys.exit("selection rejected: " + str(error))
print(json.dumps(result))
"""
    base = fixture["base"]
    for case in fixture["cases"]:
        raw = base.encode()
        if "rawBase64" in case:
            raw = b64decode(case["rawBase64"], validate=True)
        elif "before" in case:
            assert_equal(base.count(case["before"]), 1)
            raw = base.replace(case["before"], case["after"], 1).encode()
        result = subprocess.run([sys.executable, "-I", "-B", "-c", code, root / "tests/integration"],
                                input=raw, capture_output=True, cwd=work, timeout=10)
        if case["accept"]:
            assert_equal((result.returncode, result.stderr), (0, b""))
            value = json.loads(raw)
            assert_equal(json.loads(result.stdout), [value[field] for field in FIELDS])
        elif result.returncode == 0 or result.stdout or not result.stderr.startswith(b"selection rejected: "):
            raise ValueError(f"{case['id']}: expected rejection with no output: {result}")
    return len(fixture["cases"])


def packaging(binary, expected, root, work):
    selected = root / SELECTIONS
    data = selected.read_bytes()
    selected.unlink()
    (root / "selections.json").write_bytes(data)
    args = (sys.executable, "-I", "-B", root / PYTHON[0], "--ctest-regex")
    for invalid in (None, b'{"native":[]}'):
        if invalid is not None:
            selected.write_bytes(invalid)
        result = run(*args, cwd=work, check=False)
        if result.returncode == 0 or result.stdout or b"invalid CTest selections" not in result.stderr:
            raise ValueError(f"packaging error failed open: {result}")

    reordered = json.loads(data)
    reordered["native"][0], reordered["native"][1] = reordered["native"][1], reordered["native"][0]
    selected.write_text(json.dumps(reordered))
    actual = ordered(root, work)
    assert_equal(actual[0][:2], expected["native"][:2][::-1])
    try:
        compare_order(list(expected.values()), actual)
    except ValueError:
        pass
    else:
        raise ValueError("comparison missed a valid reordered selection")
    selected.write_bytes(data)

    go = work / "go"
    shutil.copy2(ROOT / "tools/go.mod", work)
    go.mkdir()
    for path in (ROOT / "tools/ctest-junit").glob("*.go"):
        if not path.name.endswith("_test.go"):
            shutil.copy2(path, go)
    invalid_binary = work / "invalid"
    build = ("go", "build", "-mod=readonly", "-trimpath", "-buildvcs=false", "-o", invalid_binary, "./go")
    missing = run(*build, cwd=work, check=False)
    if missing.returncode == 0 or b"selections.json" not in missing.stderr:
        raise ValueError(f"missing embed did not prevent build: {missing}")
    (go / "selections.json").write_bytes(b'{"native":[]}')
    run(*build, cwd=work)
    report = work / "report.xml"
    report.write_text('<testsuite><testcase name="cli" status="run"/></testsuite>')
    facts = run(binary, report, cwd=work)
    assert_equal(run(invalid_binary, report, cwd=work).stdout, facts.stdout)
    for mode in (("--policy", "--ctest-regex"), ("--policy", "--suite", "release", "--ctest-regex"),
                 ("--policy", report), ("--evidence", report)):
        result = run(invalid_binary, *mode, cwd=work, check=False)
        assert_equal((result.returncode, result.stdout, json.loads(result.stderr)["code"]),
                     (5, b"", "selection_data"))

    # A weakened reader must be rejected by the shared controls themselves.
    loader = root / LOADER
    source = loader.read_text()
    original = "if not set(release) < set(native) or set(release).intersection(groups):"
    assert_equal(source.count(original), 1)
    loader.write_text(source.replace(original, "if not set(release) < set(native):"))
    try:
        loader_controls(root, work)
    except ValueError as error:
        if not str(error).startswith("release_lift: expected rejection"):
            raise
    else:
        raise ValueError("Python control accepted a Release lift-group mutant")
    finally:
        loader.write_text(source)

    shutil.copy2(ROOT / "tools/ctest-junit/selection_test.go", go)
    shutil.copytree(ROOT / "tools/ctest-junit/testdata", go / "testdata")
    shutil.copy2(ROOT / SELECTIONS, go)
    decoder = go / "selections.go"
    source = decoder.read_text()
    original = "json.RejectUnknownMembers(true)"
    assert_equal(source.count(original), 1)
    decoder.write_text(source.replace(original, "json.RejectUnknownMembers(false)"))
    mutant = run("go", "test", "-mod=readonly", "-run", "^TestSelectionControls/unknown_field$", "./go",
                 cwd=work, check=False)
    if mutant.returncode != 1 or b"accepted=true, want false" not in mutant.stdout:
        raise ValueError(f"Go control did not reject an unknown-field mutant: {mutant}")


def ctest_selection(work, configured, expected, filters):
    work.mkdir()
    registered = [row["name"] for row in configured["tests"]]
    assert_equal(len(set(registered)), len(registered))
    for suite in ("native", "release"):
        if missing := set(expected[suite]) - set(registered):
            raise ValueError(f"{suite}: missing from retained configured inventory: {sorted(missing)}")
    lines = ["cmake_minimum_required(VERSION 3.20)", "project(selection NONE)", "enable_testing()"]
    for name in [*registered, "cli_decoy", "decoy_cli", "selection_fixture_setup"]:
        lines.append(f'add_test(NAME "{name}" COMMAND "${{CMAKE_COMMAND}}" -E true)')
    lines.extend(("set_tests_properties(selection_fixture_setup PROPERTIES FIXTURES_SETUP selection_probe)",
                  "set_tests_properties(cli PROPERTIES FIXTURES_REQUIRED selection_probe)"))
    (work / "CMakeLists.txt").write_text("\n".join(lines) + "\n")
    run("cmake", "-S", ".", "-B", "out", cwd=work)
    shutil.copy2(ROOT / "Makefile", work)
    (work / "cmake").mkdir()
    (work / "cmake/workflow.py").write_text(
        "import os, shlex, subprocess\n"
        "subprocess.run(['ctest', '--test-dir', 'out', '--show-only=json-v1', "
        "*shlex.split(os.environ['CTEST_ARGS'])], check=True)\n")
    for suite, output in filters.items():
        # Mirror the Release launcher's quoted pattern and terminal dollar for Make.
        regex = output.decode().rstrip("\n")
        selection = f'-R "{regex}$"'
        actual = run("make", "test", "CTEST_ARGS=" + selection, cwd=work).stdout
        names = [test["name"] for test in json.loads(actual)["tests"]]
        assert_equal(sorted(names), sorted([*expected[suite], "selection_fixture_setup"]))
        result = run("ctest", "--test-dir", "out", "--show-only=json-v1", "-R", regex,
                     "-FA", "^selection_probe$", cwd=work).stdout
        assert_equal(sorted(test["name"] for test in json.loads(result)["tests"]), sorted(expected[suite]))


def verify_all(binary, work):
    expected, filters = verify_provenance(binary)
    root = work / "candidate"
    install_python(root)
    print(f"{loader_controls(root, work)} shared Python decoding controls matched")
    packaging(binary, expected, root, work)
    inputs = REPLAY.MANIFEST["inputs"]
    with reader.frozen_sources(work / "frozen"):
        native, release, configured = [REPLAY.source_bytes(inputs[k])
                                       for k in ("ci5_dev", "release", "ci5_inventory")]
        canonical = (work / "frozen" / INVENTORY).read_bytes()
    ctest_selection(work / "ctest", json.loads(configured), expected, filters)
    assert_equal((ROOT / INVENTORY).read_bytes(), canonical)
    install(root, INVENTORY, canonical)
    owner = SimpleNamespace(__file__=root / PYTHON[0],
                            REQUIRED=tuple(expected["native"]), RELEASE_REQUIRED=tuple(expected["release"]))
    print(f"{len(lazy_trials(binary, work, root, canonical, native, release, owner))} live lazy controls matched")
    print("Ordered provenance, exact regex, Make/CTest, packaging and parser independence passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="forge-selection-controls-") as temp:
        verify_all(args.binary.resolve(), Path(temp))
