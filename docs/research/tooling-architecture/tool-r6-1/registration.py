"""Darwin arm64, private offline roots only. Execute inert scripts, never application tests."""
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shlex
import subprocess
import sys
import tempfile
import venv
from xml.etree import ElementTree

SOURCE = Path.cwd()
BASE = "926f4cf63af4954e0714babbeea0f9800341889c"
TESTED = "8fccb4cb73252787a8698d6e520b68be67319c00"
OUT = Path(os.environ["OUT"]).resolve()
WORK = Path(tempfile.mkdtemp(dir=OUT, prefix="registration."))
TREE = WORK / "source π"
VENV = Path(os.environ["VIRTUAL_ENV"])
LLVM = Path(os.environ["LLVM_CONFIG"])
DIRECT = os.environ["DIRECT"]
PIN = str(VENV / "bin/python")
FRAMEWORK = sys._base_executable
OTHER = "/opt/homebrew/opt/python@3.15/bin/python3.15"
ENV = dict(HOME=str(WORK), TMPDIR=str(WORK), LC_ALL="en_US.UTF-8", LLVM_CONFIG=str(LLVM),
           PATH=f"{VENV}/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin",
           CONAN_HOME=os.environ["CONAN_HOME"], PYTHONDONTWRITEBYTECODE="1", VIRTUAL_ENV=str(VENV))
sys.path.insert(0, str(SOURCE / "tools"))
import native_oracles as oracle
import process_inventory as policy
from process_evidence_fixtures import add_stream

SCRIPT = "tests/integration/test_process.py"
OBSERVER = b"""import json, sys
from pathlib import Path
from process_execution import command_digest
group = sys.argv[1].split("=")[1]
Path(group+".json").write_text(json.dumps(dict(executable=sys.executable, version=sys.version.split()[0],
    original=sys.orig_argv, argv=sys.argv, base=sys._base_executable, digest=command_digest())))
"""


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args])


def controls(group, preset, command, observed):
    name, = [name for name, role in policy.GROUPS.items() if group == role]
    case = ElementTree.Element("testcase", name=name)
    add_stream(case, preset)
    stream = case.find("system-out")
    lines = stream.text.splitlines()
    terminal = json.loads(lines[-1].removeprefix(policy.PREFIX))
    terminal[3]["command"] = observed["digest"]
    lines[-1] = policy.PREFIX + json.dumps(terminal)
    stream.text = "\n".join(lines) + "\n"

    def accepted(argv):
        try:
            policy.validate_output(case, group, command=argv, run="synthetic", preset=preset)
        except ValueError as error:
            if "wrong process producer, command or interval" not in str(error):
                raise
            return False
        return True

    visible = [observed["executable"], *command[1:]]
    alias = visible[0].replace("/bin/", "/bin/./", 1)
    assert visible[0] != alias and os.path.samefile(alias, visible[0])
    different = DIRECT if os.path.samefile(OTHER, visible[0]) else OTHER
    assert not os.path.samefile(different, visible[0])
    assert accepted(visible) and policy.digest(visible) == observed["digest"]
    for index, value in ((0, alias), (0, different), (3, "--group=wrong"), (4, visible[4]+".wrong")):
        changed = visible.copy()
        changed[index] = value
        assert not accepted(changed)
    matches = accepted(command)
    assert matches == (observed["digest"] == policy.digest(command))
    return dict(registered=matches, visible=True, alias=False, other=False, argument=False, product=False)


def observe(build, config, commands, env, expect_match):
    # Replace only the workload bytes in the disposable projection. Keep even argv[2] exact.
    script = TREE / SCRIPT
    original = script.read_bytes()
    assert original == git("show", f"{TESTED}:{SCRIPT}")
    isolated = Path(tempfile.mkdtemp(dir=WORK))
    lines = []
    for group, command in commands.items():
        assert command[1:4] == ["-B", str(script), "--group=" + group]
        words = " ".join(json.dumps(arg, ensure_ascii=False) for arg in command)
        lines.append(f"add_test({group} {words})")
    (isolated / "CTestTestfile.cmake").write_text("\n".join(lines) + "\n")
    ctest = ["ctest", "--test-dir", isolated, "-C", config]
    rows = json.loads(subprocess.check_output([*ctest, "--show-only=json-v1"], env=env))["tests"]
    assert len(rows) == len(commands) and {r["name"]: r["command"] for r in rows} == commands
    late = None
    try:
        script.write_bytes(OBSERVER)
        subprocess.run([*ctest, "--no-tests=error", "--output-on-failure"], env=env, check=True,
                       timeout=25, stdout=sys.stderr)
        if build.name == "dev":
            # Change only the runtime environment after successful registration.
            argv = commands["process"]
            proc = subprocess.run(argv, cwd=isolated, env=env | dict(PYTHONEXECUTABLE=argv[0]),
                                  capture_output=True, text=True, timeout=10)
            late = proc.stderr.splitlines()[-1]
            assert proc.returncode != 0 and late == "ValueError: unexpected process Python launcher or executable"
    finally:
        script.write_bytes(original)
    results = {}
    for group, command in commands.items():
        child = json.loads((isolated / f"{group}.json").read_bytes())
        assert child["original"][1:] == command[1:] and child["argv"] == command[2:]
        assert os.path.samefile(command[0], child["executable"])
        accepted = controls(group, build.name, command, child)
        assert accepted["registered"] == expect_match
        results[group] = dict(command=command, digest=policy.digest(command), child=child, accepts=accepted)
    if late:
        results["process"]["late_override_rejection"] = late
    return results


def inventory(build, env):
    preset = build.name
    config = "Release" if preset == "release" else "Debug"
    ctest = ["ctest", "--test-dir", build, "-C", config, "--show-only=json-v1"]
    raw = subprocess.check_output(ctest, env=env)
    rows = json.loads(raw, object_pairs_hook=policy.unique)["tests"]
    assert len(rows) == (88 if preset == "release" else 89)
    selected = rows
    if preset == "release":
        regex = subprocess.check_output([PIN, "-B", "tools/native_oracles.py", "--suite", "release",
                                         "--ctest-regex"], env=env, text=True).strip()
        selected = json.loads(subprocess.check_output([*ctest, "-R", regex], env=env))["tests"]
    commands = oracle.configured_commands(selected, preset)
    assert commands == policy.validate_configuration(rows, preset)
    return raw, rows, dict(full=len(rows), selected=len(selected), rows_sha256=policy.digest(rows)), commands


def configure(source, env, preset, override=None, testing=True, provision=False):
    local = env.copy()
    if override:
        local["CMAKE_ARGS"] = shlex.join(["-DPython3_EXECUTABLE=" + str(override)])
    if provision:
        subprocess.run(["make", "provision", "CACHE_ONLY=1", f"PRESET={preset}"], cwd=source,
                       env=local, check=True, stdout=sys.stderr, timeout=90)
    return subprocess.run(["make", "configure", f"PRESET={preset}", "BUILD_TESTING="+("ON" if testing else "OFF")],
                          cwd=source, env=local, stderr=subprocess.STDOUT, stdout=subprocess.PIPE,
                          text=True, timeout=90)


def cached():
    result = {}
    for preset in ("dev", "sanitize", "release"):
        env = ENV | dict(BUILD_ROOT=str(OUT / "recheck"))
        build = OUT / "recheck" / preset
        before = json.loads((OUT / f"{preset}.before.json").read_bytes())["tests"]
        proc = configure(SOURCE, env, preset)
        assert proc.returncode == 0, proc.stdout
        raw, rows, summary, commands = inventory(build, env)
        assert rows == before and all(v[0] == PIN for v in commands.values())
        result[preset] = dict(summary, original_rows_sha256=policy.digest(before), launcher=PIN)
    return result


def matrix():
    TREE.mkdir()
    members = ("CMakeLists.txt", "CMakePresets.json", "Makefile", "conanfile.py", "conan.lock",
               "requirements-build.txt", "conan", "cmake", "cli", "compiler", "runtime", "tests")
    subprocess.run(["tar", "-xf", "-", "-C", TREE], input=git("archive", TESTED, *members), check=True)
    cases = {}

    def run(label, directory, python, expected, *, preset="sanitize", overrides=None, error=None, omit=False):
        env = ENV | dict(BUILD_ROOT=str(WORK / directory)) | (overrides or {})
        if label == "discovery":
            env.pop("VIRTUAL_ENV")
        build = WORK / directory / preset
        generated = build / "tests/CTestTestfile.cmake"
        old = generated.read_bytes() if generated.exists() else None
        proc = configure(TREE, env, preset, python, provision=not build.exists())
        (WORK / (label + ".log")).write_text(proc.stdout)
        print(label, proc.returncode, file=sys.stderr, flush=True)
        record = dict(override=str(python) if python else None, preset=preset, exit=proc.returncode)
        cases[label] = record
        if error:
            message = proc.stdout[proc.stdout.find("CMake Error"):]
            assert proc.returncode and "Cannot establish exact Python command binding" in message, proc.stdout
            assert all(s in message for s in (f"Python3_EXECUTABLE={expected}", error, "-DPython3_EXECUTABLE=")), message
            assert (generated.read_bytes() if generated.exists() else None) == old
            record.update(diagnostic=message.strip(), generated="unchanged" if old else "absent")
            return
        assert proc.returncode == 0, proc.stdout
        raw, rows, summary, commands = inventory(build, env)
        (WORK / (label + ".json")).write_bytes(raw)
        assert all(c[0] == str(expected) for c in commands.values())
        config = "Release" if preset == "release" else "Debug"
        record.update(summary, groups=observe(build, config, commands, env, not omit))

    venv_path = WORK / "venv π"
    venv.EnvBuilder(symlinks=True, with_pip=False).create(venv_path)
    unicode_python = venv_path / "bin/python"
    for preset in ("dev", "sanitize", "release"):
        run("pinned-" + preset, "explicit", PIN, PIN, preset=preset)
    run("active", "active", None, VENV / "bin/python3.12")
    run("direct", "direct", DIRECT, DIRECT)
    run("opt-315", "opt-315", OTHER, OTHER)
    run("unicode", "unicode", unicode_python, unicode_python)
    run("base", "framework", FRAMEWORK, FRAMEWORK, error="sys.executable=" + DIRECT)
    discovery = "/opt/homebrew/Frameworks/Python.framework/Versions/3.15/bin/python3.15"
    run("discovery", "discovery", None, discovery, error="sys.executable=" + OTHER)
    run("changed-valid", "explicit", DIRECT, DIRECT)
    run("bad-cache", "explicit", FRAMEWORK, FRAMEWORK, error="sys.executable=" + DIRECT)
    run("still-bad", "explicit", None, FRAMEWORK, error="sys.executable=" + DIRECT)
    run("recovered", "explicit", PIN, PIN)
    run("environment", "explicit", None, PIN, overrides={"PYTHONEXECUTABLE": PIN},
        error="unexpected process Python launcher")
    run("launcher", "explicit", None, PIN, overrides={"__PYVENV_LAUNCHER__": PIN})
    run("no-orig-argv", "explicit", "/usr/bin/python3", "/usr/bin/python3", error="requires sys.orig_argv")

    # Forward CMake's discovery calls. Intercept only this project's -B script.
    for label, body, error in (
        ("failed", "exit 42", "Probe status: 42"),
        ("malformed", 'printf "sys.executable=%s\\nextra" "$0"', "extra"),
        ("empty", "exit 0", "Probe status: 0"),
        ("timeout", "exec /bin/sleep 12", "timeout"),
        ("different", 'exec ' + OTHER + ' "$@"', "sys.executable=" + OTHER),
    ):
        wrapper = WORK / label / "python"
        wrapper.parent.mkdir()
        wrapper.write_text('#!/bin/sh\ncase "$2" in\n*/probe_process_interpreter.py) ' + body
                           + ' ;;\n*) exec ' + DIRECT + ' "$@" ;;\nesac\n')
        wrapper.chmod(0o700)
        run(label, "explicit", wrapper, wrapper, error=error)
    run("recover-again", "explicit", PIN, PIN)
    for preset in ("dev", "release"):
        run("reject-" + preset, "explicit", FRAMEWORK, FRAMEWORK, preset=preset, error="sys.executable=" + DIRECT)

    # Omit exactly the production block in the private copy, leaving registration and producer intact.
    cmake = TREE / "tests/CMakeLists.txt"
    before = cmake.read_bytes()
    assert before == git("show", TESTED + ":tests/CMakeLists.txt")
    cmake.write_bytes(git("show", BASE + ":tests/CMakeLists.txt"))
    run("omission", "framework", FRAMEWORK, FRAMEWORK, omit=True)
    cmake.write_bytes(before)
    run("restored", "framework", FRAMEWORK, FRAMEWORK, error="sys.executable=" + DIRECT)
    return cases


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions for these controls")
    assert platform.system() == "Darwin" and platform.machine() == "arm64"
    assert sys.executable == PIN and sys.version_info[:2] == (3, 12)
    assert git("rev-parse", "HEAD").decode().strip() == TESTED
    assert not git("status", "--porcelain", "--", "tests", "cmake", "tools")
    print(WORK, file=sys.stderr)
    data = dict(revision=TESTED, baseline=BASE, observer_sha256=sha256(OBSERVER).hexdigest(),
                cached=cached(), matrix=matrix())
    text = json.dumps(data, indent=1, ensure_ascii=False)
    for path, marker in ((SOURCE, "$SOURCE"), (WORK, "$WORK"), (VENV, "$VENV"), (LLVM.parents[1], "$LLVM")):
        text = text.replace(str(path), marker)
    assert "/Users/" not in text
    print(text)
