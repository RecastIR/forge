"""One Darwin invocation probe and two O0 link controls. No guest code runs."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time
from unittest import mock
import venv
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tests/integration"))

import process_inventory as policy
from test_process_inventory import CommandInvocation, invocation_inventory


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def run(evidence, name, argv, *, env=None, expected=0):
    remaining = int(os.environ["DIAGNOSTIC_DEADLINE"]) - time.time()
    require(remaining > 0, f"{name}: assigned deadline reached")
    argv = list(map(os.fsdecode, argv))
    print(json.dumps([name, argv]), flush=True)
    write(evidence / f"{name}.command.json", argv)
    try:
        result = subprocess.run(argv, capture_output=True, timeout=min(35, remaining), env=env)
    except subprocess.TimeoutExpired as error:
        (evidence / f"{name}.stdout").write_bytes(error.stdout or b"")
        (evidence / f"{name}.stderr").write_bytes(error.stderr or b"")
        write(evidence / f"{name}.status.json", {"timeout": True})
        raise
    (evidence / f"{name}.stdout").write_bytes(result.stdout)
    (evidence / f"{name}.stderr").write_bytes(result.stderr)
    write(evidence / f"{name}.status.json", {"exit": result.returncode})
    if expected is not None:
        require(result.returncode == expected, f"{name}: exit {result.returncode}, expected {expected}")
    return result


def executable_identity(command):
    path = Path(command)
    return {"path": str(path), "resolved": str(path.resolve(strict=True)), "sha256": digest(path)}


def ctest_probe(evidence, temp, *, framework):
    launcher = temp / "forge-python"
    venv.EnvBuilder(with_pip=False, symlinks=True).create(launcher)
    launcher = launcher / "bin/python"
    resolved = launcher.resolve(strict=True)
    app = resolved.parent.parent / "Resources/Python.app/Contents/MacOS/Python" if framework else resolved
    if framework:
        require(resolved.parts[-5:] == ("Python.framework", "Versions", "3.12", "bin", "python3.12"),
                f"unexpected CPython framework launcher {resolved}")
    write(evidence / "python-identities.json",
          {name: executable_identity(path) for name, path in
           (("outer", sys.executable), ("launcher", launcher), ("app", app))})

    harness = CommandInvocation()
    observed = []
    controls = (("dev", "dev", launcher), ("sanitize", "sanitize", launcher), ("release", "release", launcher),
                ("direct", "release", app), ("conflict", "release", launcher),
                ("changed", "release", launcher))
    for label, preset, interpreter in controls:
        if label == "conflict" and not framework:
            continue
        root = temp / f"forge command {label}"
        build = harness.configure(root, preset, interpreter)
        script = root / "tests/integration/test_process.py"
        script.write_text(
            "import json, os, platform, sys\n"
            "print('interpreter ' + json.dumps(dict("
            " executable=sys.executable, base=sys._base_executable, version=sys.version,"
            " implementation=sys.implementation.name, machine=platform.machine(),"
            " override=os.environ.get('PYTHONEXECUTABLE'))), flush=True)\n" + script.read_text()
        )
        config = "Release" if preset == "release" else "Debug"
        ctest = ["ctest", "--test-dir", build, "-C", config]
        inventory = run(evidence, label + "-inventory", [*ctest, "--show-only=json-v1"]).stdout
        configured = policy.validate_configuration(json.loads(inventory)["tests"], preset)
        run_id = f"{os.getenv('GITHUB_RUN_ID', 'local')}-{label}"
        env = os.environ | {"FORGE_TEST_RUN_ID": run_id, "FORGE_MEMORY_EVENT_CONFIGURATION": preset,
                            "FORGE_MEMORY_EVENT_EVIDENCE": str(build / "managed.txt")}
        for key in ("PYTHONEXECUTABLE", "__PYVENV_LAUNCHER__"):
            env.pop(key, None)
        if label == "conflict":
            env["PYTHONEXECUTABLE"] = str(resolved)
        if label == "changed":
            registration = build / "CTestTestfile.cmake"
            original = registration.read_text()
            changed = original.replace('"arm64")', '"arm64-altered")')
            require(changed != original, "changed-command control did not change its CTest registration")
            registration.write_text(changed)
            actual = json.loads(run(evidence, label + "-actual-inventory",
                                    [*ctest, "--show-only=json-v1"]).stdout)["tests"]
            actual = next(row["command"] for row in actual if row["name"] == "guest_process")
            require(actual == [*configured["process"][:-1], "arm64-altered"],
                    "changed-command control altered more than the intended token")
        report = evidence / f"{label}.xml"
        result = run(evidence, label + "-ctest", [*ctest, "-R", "^guest_process(_managed)?$", "--output-junit", report,
                                                 "--output-on-failure", "--test-output-size-passed", "1048576",
                                                 "--test-output-size-failed", "1048576"], env=env,
                     expected=None if label == "conflict" else 0)
        cases = ElementTree.parse(report).findall(".//testcase")
        with mock.patch.object(policy, "inventory", invocation_inventory):
            if label in ("conflict", "changed"):
                case, = [case for case in cases if case.get("name") == "guest_process"]
                output = case.findtext("system-out")
                if label == "conflict":
                    require(result.returncode != 0 and "unexpected process Python launcher or executable" in output
                            and policy.PREFIX + '["complete"' not in output
                            and not (build / "process.txt").exists(),
                            "conflicting override did not fail before completion")
                    rejection = "producer rejected conflicting interpreter"
                else:
                    policy.validate_output(case, "process", command=actual, run=run_id, preset=preset)
                    try:
                        policy.validate_output(case, "process", command=configured["process"],
                                               run=run_id, preset=preset)
                    except ValueError as error:
                        require("wrong process producer" in str(error), str(error))
                        rejection = str(error)
                    else:
                        raise ValueError("changed CTest invocation admitted against the original command")
                observed.append({"control": label, "rejection": rejection})
                continue
            _, receipts = policy.results(cases, release=preset == "release", commands=configured,
                                         run=run_id, preset=preset)
            for case in cases:
                name = case.get("name")
                if name not in policy.GROUPS:
                    continue
                group = policy.GROUPS[name]
                output = case.findtext("system-out")
                identity, = [json.loads(line.removeprefix("interpreter ")) for line in output.splitlines()
                             if line.startswith("interpreter ")]
                invocation, = [json.loads(line.removeprefix("invocation ")) for line in output.splitlines()
                               if line.startswith("invocation ")]
                executable, original, script_argv = invocation
                command = configured[group]
                expected_first = str(app) if framework and label != "direct" else command[0]
                require(original == [expected_first, *command[1:]] and script_argv == command[2:]
                        and executable == identity["executable"] == command[0]
                        and identity["implementation"] == "cpython", f"{label}/{group}: argv or identity changed")
                if framework:
                    require(identity["machine"] == "arm64" and identity["version"].startswith("3.12.10 "),
                            "unexpected framework architecture or patch version")
                    if label != "direct":
                        require(Path(identity["base"]).resolve(strict=True) == resolved
                                and policy.digest(original) != receipts[group]["command"],
                                "framework substitution or base identity missing")
                require(receipts[group]["command"] == policy.digest(command)
                        and receipts[group]["artifact"] == digest(build / f"{group}.txt"),
                        f"{label}/{group}: terminal digests differ")
                harness.reject_changed_command(case, group, command, run_id, preset)
                observed.append({"control": label, "group": group, "configured": command, "orig_argv": original,
                                 "identity": identity, "terminal": receipts[group]})
    write(evidence / "ctest-summary.json", observed)


ATOMIC = ("__atomic_monitor_global", "__atomic_wait_global_table", "__atomic_notify_all_global_table")


def scalar_probe(evidence, temp, llvm):
    old = json.loads((HERE / "scalar-input.json").read_bytes())
    env = os.environ.copy()
    env["DEVELOPER_DIR"] = "/Applications/Xcode_26.6.app/Contents/Developer"
    target = old["target"]

    def capture(name, *argv, expected=0):
        return run(evidence, name, argv, env=env, expected=expected)

    def output(name, *argv, standard_error=False):
        result = capture(name, *argv)
        return (result.stderr if standard_error else result.stdout).decode().strip()

    require(output("xcode", "xcodebuild", "-version") == "Xcode 26.6\nBuild version 17F113",
            "retained Xcode build unavailable")
    sdk = output("sdk-path", "xcrun", "--sdk", "macosx", "--show-sdk-path")
    require(output("sdk-version", "xcrun", "--sdk", "macosx", "--show-sdk-version") == "26.5"
            and output("sdk-build", "xcrun", "--sdk", "macosx", "--show-sdk-build-version") == "25F70",
            "retained macOS SDK unavailable")
    require(Path(sdk).resolve() == Path(old["sdk"]).resolve(), "selected SDK differs from retained SDK")
    sdk = old["sdk"]
    driver = output("apple-driver-path", "xcrun", "--find", "clang++")
    linker = output("apple-linker-path", "xcrun", "--find", "ld")
    paths = {"clang++": str(llvm / "clang++"), "opt": str(llvm / "opt"), "llc": str(llvm / "llc"),
             "link-driver": driver, "linker": linker}
    for name, path in paths.items():
        require(digest(path) == old["tools"][name]["sha256"], f"{name}: tool differs from retained tool")
    write(evidence / "scalar-tools.json", {name: executable_identity(path) for name, path in paths.items()})
    for name, path in paths.items():
        capture("tool-" + name, path, "-version_details" if name == "linker" else "--version")

    for name, checksum in old["sources"].items():
        source = ROOT / name
        require(digest(source) == checksum, f"archived source differs: {name}")
        copy = temp / "sources" / name
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(source.read_bytes())

    out = temp / "O0/native"
    out.mkdir(parents=True)
    original_paths = {item["path"]: paths[name] for name, item in old["tools"].items()}
    original_paths["--ld-path=" + old["tools"]["linker"]["path"]] = "--ld-path=" + linker

    def retained(name):
        return [str(temp) + word[len(old["output"]):] if word.startswith(old["output"] + "/")
                else original_paths.get(word, word) for word in old["commands"][name]]

    environment = retained("cxx-environment")
    macros = output("original-cxx-environment", *environment)
    require(re.search(r"^#define _LIBCPP_VERSION 230105$", macros, re.M), "original libc++ version differs")
    lib = (Path(sdk) / "usr/lib/libc++.tbd").resolve(strict=True)
    exports = lib.read_text()
    lines = [line for line in exports.splitlines() if "__atomic_" in line]
    (evidence / "sdk-libcxx-atomic.txt").write_text("\n".join(lines) + "\n")
    write(evidence / "sdk-libcxx.json", {"path": str(lib), "sha256": digest(lib)})
    require(lines and all(symbol not in exports for symbol in ATOMIC), "SDK atomic exports differ")

    for name in ("O0-native-atomic-access-opt", "O0-native-atomic-access-object", "O0-native-compile",
                 "O0-helpers-compile"):
        capture("original-" + name, *retained(name))
    atomic_object = digest(out / "atomic-access.o")
    def select_apple_headers():
        apple_search = output("apple-header-search", driver, "-std=c++20", "--target=" + target, "-isysroot", sdk,
                              "-E", "-v", "-x", "c++", "/dev/null", standard_error=True)
        header_paths = [Path(line.strip()).resolve() for line in apple_search.splitlines()
                        if line.strip().endswith("/include/c++/v1")]
        header = next((item for item in header_paths if (item / "version").is_file()), None)
        require(header is not None and (header.is_relative_to(Path(env["DEVELOPER_DIR"]).resolve())),
                "selected Apple libc++ header path unavailable")
        header_flags = ["-nostdinc++", "-isystem", str(header)]
        selected = [environment[0], *header_flags, *environment[1:]]
        candidate_search = output("candidate-header-search", *selected, "-v", standard_error=True)
        require(str(header) in candidate_search, "pinned Clang did not select the Apple headers")
        apple_macros = output("apple-cxx-environment", driver, *environment[1:])
        candidate_macros = output("candidate-cxx-environment", *selected)
        versions = [re.findall(r"^#define _LIBCPP_VERSION (\d+)$", text, re.M)
                    for text in (apple_macros, candidate_macros)]
        require(versions[0] and versions[0] == versions[1] and versions[0] != ["230105"],
                "candidate libc++ version does not match the selected Apple headers")
        write(evidence / "header-identity.json",
              {"directory": str(header), "macros": versions[0],
               "sha256": {name: digest(header / name) for name in ("version", "latch", "atomic", "__config")}})
        return header_flags

    for control in ("original", "candidate"):
        if control == "candidate":
            header_flags = select_apple_headers()
            for name in ("O0-native-compile", "O0-helpers-compile"):
                argv = retained(name)
                capture("candidate-" + name, argv[0], *header_flags, *argv[1:])
            require(digest(out / "atomic-access.o") == atomic_object, "atomic-access.o changed")
        for name in ("native", "helpers", "atomic-access"):
            path = out / (name + ".o")
            symbols = output(f"{control}-{name}-undefined", "xcrun", "nm", "-u", str(path))
            write(evidence / f"{control}-{name}-object.json", {"path": str(path), "sha256": digest(path)})
            if control == "original" and name == "native":
                require(all(symbol in symbols for symbol in ATOMIC), "expected object references absent")
        expansion = capture(control + "-link-plan", *retained("O0-link-plan")).stderr.decode()
        require(all(value in expansion for value in ('"-platform_version" "macos" "11.0.0" "26.5"', '"-lc++"', linker)),
                "retained linker, deployment, SDK or libc++ flag changed")
        result = capture(control + "-link", *retained("O0-link"), expected=None)
        if control == "original":
            require(result.returncode != 0 and all(symbol in result.stderr.decode() for symbol in ATOMIC),
                    "original link failure did not reproduce")
        else:
            require(result.returncode == 0, "matching Apple headers did not fix the O0 link")
            capture("candidate-load-commands", "xcrun", "otool", "-l", str(out / "experiment"))
            write(evidence / "candidate-product.json", {"sha256": digest(out / "experiment")})


def main():
    require((platform.system(), platform.machine()) == ("Darwin", "arm64"), "Darwin ARM64 required")
    evidence, temporary, llvm = map(Path, sys.argv[1:])
    evidence.mkdir(exist_ok=True)
    ctest = temporary / "ctest"
    ctest.mkdir()
    outcomes = {}
    for name, probe in (("F2", lambda: ctest_probe(evidence, ctest, framework=True)),
                        ("F3", lambda: scalar_probe(evidence, temporary / "scalar", llvm))):
        try:
            probe()
        except (OSError, ValueError, AssertionError, subprocess.SubprocessError) as error:
            outcomes[name] = {"passed": False, "error": str(error)}
            print(f"{name}: {error}", file=sys.stderr, flush=True)
        else:
            outcomes[name] = {"passed": True}
        write(evidence / "outcomes.json", outcomes)
    return int(not all(result["passed"] for result in outcomes.values()))


if __name__ == "__main__":
    sys.exit(main())
