"""Darwin interpreter registration controls. Configure only, run inert probes."""
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shlex
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

SOURCE = Path.cwd()
MAIN = Path(os.environ["I"])
R5 = Path(os.environ["R5"])
RECONCILED = "2e8e43f926b931a668c428a0989ff0ba4258cef1"
CHECKOUTS = {
    "main": (MAIN, "137e807786a8c94cd017415fd80c4fbf3cadbdb3"),
    "r5": (R5, "016ab9f7830195a8ef5ed9c9ee91b33e6c5a6ce9"),
    "r6": (SOURCE, RECONCILED),
}
OBSERVER = "docs/research/tooling-architecture/tool-r5/environment.py"
INPUTS = (
    "Makefile", "cmake/workflow.py", "CMakeLists.txt", "CMakePresets.json",
    "cmake/dependencies.cmake", "cmake/llvm.cmake", "conanfile.py", "conan.lock",
    "conan/profiles/macos-arm64-appleclang", "requirements-build.txt",
    ".github/actions/native-setup/action.yml", "tests/CMakeLists.txt", "tools/native_oracles.py",
    "tests/integration/test_build.py", "tests/integration/test_process_inventory.py",
    "tests/integration/test_process.py", "tests/integration/process_execution.py",
    "tests/integration/process_inventory.py", "tests/integration/process-inventory.json",
    "tests/integration/lift_inventory.py", "tests/integration/lift-inventory.json",
    "tests/integration/process_evidence_fixtures.py", "tests/integration/lift_evidence_fixtures.py",
)
VENV = Path(os.environ["VIRTUAL_ENV"])
DIRECT = Path(os.environ["DIRECT"])
LLVM = Path(os.environ["LLVM_CONFIG"])
WORK = Path(tempfile.mkdtemp(dir=os.environ["OUT"], prefix="interpreter.")).resolve()
ENV = {
    "PATH": str(VENV / "bin") + ":/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin",
    "HOME": str(WORK), "TMPDIR": str(WORK), "PYTHONDONTWRITEBYTECODE": "1",
    "LLVM_CONFIG": str(LLVM), "CONAN_HOME": os.environ["CONAN_HOME"], "LC_ALL": "en_US.UTF-8",
}
sys.path.insert(0, str(SOURCE / "tools"))
import native_oracles as oracle
import process_inventory as policy
from process_evidence_fixtures import add_stream


def sources():
    result = {}
    for label, (repo, revision) in CHECKOUTS.items():
        paths = list(INPUTS)
        if label != "main":
            paths.extend((OBSERVER, "tests/integration/ctest_selections.py", "tools/ctest-junit/selections.json"))
        hashes = {}
        for path in paths:
            raw = (repo / path).read_bytes()
            expected = subprocess.check_output(["git", "--no-replace-objects", "show", f"{revision}:{path}"], cwd=repo)
            if raw != expected:
                raise ValueError(f"unexpected source drift in {label} {path}")
            hashes[path] = sha256(raw).hexdigest()
        result[label] = dict(revision=revision, sha256=hashes)
    return result


def nested(repo, python):
    # R5's observer records the unmodified verdict even when the nested test fails.
    run = subprocess.run([python, "-B", R5 / OBSERVER], cwd=repo, env=ENV,
                         check=True, text=True, capture_output=True)
    data = json.loads(run.stdout)
    if not data["passed"]:
        if "wrong process producer, command or interval" not in run.stderr:
            raise ValueError(run.stderr)
        data["failure"] = "wrong process producer, command or interval"
    return data


def validate(group, configured, child):
    # Use a synthetic stream solely to exercise the existing command comparison
    # with the real probe digest. Never publish a producer or application receipt.
    name, = [name for name, role in policy.GROUPS.items() if group == role]
    case = ElementTree.Element("testcase", name=name)
    add_stream(case, "sanitize")
    stream = case.find("system-out")
    lines = stream.text.splitlines()
    terminal = json.loads(lines[-1].removeprefix(policy.PREFIX))
    terminal[3]["command"] = child["digest"]
    lines[-1] = policy.PREFIX + json.dumps(terminal)
    stream.text = "\n".join(lines) + "\n"

    def accepted(command):
        try:
            policy.validate_output(case, group, command=command, run="synthetic", preset="sanitize")
        except ValueError as error:
            if "wrong process producer, command or interval" not in str(error):
                raise
            return False
        return True

    visible = [child["executable"], *configured[1:]]
    wrong = visible.copy()
    wrong[4] += ".wrong"
    alias = visible.copy()
    alias[0] = alias[0].replace("/bin/", "/bin/./", 1)
    if alias == visible or not os.path.samefile(alias[0], visible[0]):
        raise ValueError("expected a distinct spelling of the same interpreter")
    results = dict(configured=accepted(configured), child_visible=accepted(visible),
                   wrong_launcher=accepted(alias), wrong_product=accepted(wrong))
    if not results["child_visible"] or results["wrong_launcher"] or results["wrong_product"]:
        raise ValueError(results)
    if results["configured"] != (child["digest"] == policy.digest(configured)):
        raise ValueError("incorrect command digest comparison")
    return results


def probes(root, commands, env):
    probe = root / "probe"
    probe.mkdir()
    observer = probe / "observe.py"
    observer.write_text(f"""import json, sys
from pathlib import Path
sys.path.insert(0, {str(SOURCE / 'tests/integration')!r})
from process_execution import command_digest
group = sys.argv[1].split('=')[1]
Path(group+'.json').write_text(json.dumps(dict(executable=sys.executable, version=sys.version.split()[0],
    original=sys.orig_argv, argv=sys.argv, base=sys._base_executable, digest=command_digest())))
""")
    substituted = {}
    for group, original in commands.items():
        if original[1:3] != ["-B", str(SOURCE / "tests/integration/test_process.py")]:
            raise ValueError("unexpected test script")
        substituted[group] = [*original[:2], str(observer), *original[3:]]
    # Run only the isolated synthetic test file, never the original registered suite.
    lines = [f"add_test({name} {' '.join(json.dumps(word, ensure_ascii=False) for word in argv)})"
             for name, argv in substituted.items()]
    (probe / "CTestTestfile.cmake").write_text("\n".join(lines) + "\n")
    ctest = ["ctest", "--test-dir", probe, "-C", "Debug"]
    listing = subprocess.check_output([*ctest, "--show-only=json-v1"], env=env)
    tests = json.loads(listing)["tests"]
    if len(tests) != 2 or {t["name"]: t["command"] for t in tests} != substituted:
        raise ValueError("probe registration changed")
    subprocess.run([*ctest, "--output-on-failure", "--no-tests=error"], env=env,
                   check=True, stdout=sys.stderr)
    result = {}
    for group, argv in substituted.items():
        child = json.loads((probe / f"{group}.json").read_bytes())
        if child["original"][1:] != argv[1:] or child["argv"] != argv[2:]:
            raise ValueError("probe arguments changed")
        same = os.path.samefile(argv[0], child["executable"])
        if not same:
            raise ValueError("different interpreter selected")
        result[group] = dict(registration=commands[group], registration_sha256=policy.digest(commands[group]),
                             probe_sha256=policy.digest(argv), same_file=same, child=child,
                             accepts=validate(group, argv, child))
    return result


def registration(label, selected):
    root = WORK / label
    root.mkdir()
    env = ENV | {"BUILD_ROOT": str(root)}
    if label != "discovery":
        env["VIRTUAL_ENV"] = str(VENV)
    if selected:
        env["CMAKE_ARGS"] = shlex.join(["-DPython3_EXECUTABLE=" + str(selected)])
    for action in (["provision", "CACHE_ONLY=1"], ["configure", "BUILD_TESTING=ON"]):
        with (root / (action[0] + ".log")).open("wb") as log:
            subprocess.run(["make", *action, "PRESET=sanitize"], env=env, check=True,
                           stdout=log, stderr=subprocess.STDOUT)
    build = root / "sanitize"
    capture = subprocess.check_output(["ctest", "--test-dir", build, "-C", "Debug", "--show-only=json-v1"], env=env)
    (root / "inventory.json").write_bytes(capture)
    tests = json.loads(capture, object_pairs_hook=policy.unique)["tests"]
    commands = oracle.configured_commands(tests, "sanitize")
    if len(tests) != 89 or set(commands) != {"process", "managed"}:
        raise ValueError("incomplete Sanitize suite")
    return dict(override=str(selected) if selected else None, active_venv="VIRTUAL_ENV" in env,
                configured=len(tests), capture_sha256=sha256(capture).hexdigest(),
                groups=probes(root, commands, env))


def main():
    if (platform.system(), platform.machine()) != ("Darwin", "arm64") or sys.version_info[:2] != (3, 12):
        raise ValueError("use native Darwin arm64 and Python 3.12")
    baseline = sources()
    result = dict(sources=baseline, host=platform.platform(), observer_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                  tools={name: subprocess.check_output([name, "--version"], env=ENV, text=True).splitlines()[0]
                         for name in ("conan", "cmake", "ctest", str(LLVM))})
    result["nested"] = {label: {mode: nested(repo, python) for mode, python in
                                (("direct", DIRECT), ("venv", VENV / "bin/python"))}
                        for label, (repo, _) in CHECKOUTS.items()}
    selections = dict(pinned=VENV / "bin/python", active=None, direct=DIRECT,
                      base=sys._base_executable, discovery=None)
    result["sanitizer_registration"] = {k: registration(k, v) for k, v in selections.items()}
    if sources() != baseline:
        raise ValueError("source changed during investigation")
    # Hash raw bytes first. Only displayed local path prefixes are abbreviated.
    text = json.dumps(result, indent=2)
    for path, alias in ((SOURCE, "$SOURCE"), (WORK, "$WORK"), (VENV, "$VENV"), (LLVM.parents[1], "$LLVM")):
        text = text.replace(str(path), alias)
    if "/Users/" in text:
        raise ValueError("unredacted local path")
    print(text)


if __name__ == "__main__":
    main()
