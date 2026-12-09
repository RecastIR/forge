"""Record a fresh, supplemental standalone-core build for CPU.3d inspection.

Uses the repository's existing CMake core configuration. This diagnostic build
record is not a hosted producer receipt or a qualification-evidence format.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import time


ROOT = Path(__file__).resolve().parents[3]
PROBE = Path(__file__).with_name("lift_probe.cpp")


def identity(path):
    data = path.read_bytes()
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def source_paths(root=ROOT):
    listed = subprocess.check_output(["git", "ls-files", "compiler", "runtime/include", "cmake",
        "CMakeLists.txt", "runtime/CMakeLists.txt"], cwd=root, text=True).splitlines()
    listed.extend(("docs/research/cpu3d-sequences/lift_probe.cpp",
                   "docs/research/cpu3d-sequences/capture_producer.py"))
    return sorted(set(listed))


def sources(root=ROOT):
    return {path: identity(root / path) for path in source_paths(root)}


def validate_record(record, probe, root=ROOT):
    """Bind actual local inputs, source revision, archive and linked probe."""
    if not isinstance(record, dict) or record.get("schema") != "forge.cpu3d-probe-build.v1" or record.get("status") != "passed":
        raise ValueError("producer build record is incomplete or incompatible")
    before, after = record.get("sources_before"), record.get("sources_after")
    if before != after or before != sources(root):
        raise ValueError("producer source snapshot differs from current inspection sources")
    revision = record.get("source_revision", "")
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("producer source revision must identify a committed Git object")
    for path, expected in before.items():
        committed = subprocess.run(["git", "show", revision + ":" + path], cwd=root,
                                   capture_output=True, check=False)
        if committed.returncode or hashlib.sha256(committed.stdout).hexdigest() != expected["sha256"]:
            raise ValueError("producer sources do not match the recorded committed revision: " + path)
    for name in ("cmake", "compiler", "llvm_config", "core_archive", "configuration", "probe"):
        item = record.get(name, {})
        path = Path(item.get("path", ""))
        if not path.is_file() or identity(path) != {key: item.get(key) for key in ("sha256", "bytes")}:
            raise ValueError("producer artifact identity differs: " + name)
    if Path(record["probe"]["path"]).resolve() != probe.resolve():
        raise ValueError("selected probe differs from the recorded linked producer")
    commands = record.get("commands", [])
    if [row.get("label") for row in commands] != ["configure", "build-core", "link-probe"]:
        raise ValueError("producer build command sequence differs")
    if any(row.get("exit_code") != 0 for row in commands):
        raise ValueError("producer build command did not complete successfully")
    for row in commands:
        for stream in ("stdout", "stderr"):
            item = row.get(stream, {})
            path = Path(item.get("path", ""))
            if not path.is_file() or identity(path) != {key: item.get(key) for key in ("sha256", "bytes")}:
                raise ValueError("producer build log identity differs: " + row["label"] + "/" + stream)
    build = Path(record["core_archive"]["path"]).parent
    llvm = Path(record["compiler"]["path"]).parent
    configure = commands[0]["argv"]
    required = [record["cmake"]["path"], "-S", str(root), "-B", str(build),
                "-DFORGE_BUILD_CLI=OFF", "-DBUILD_TESTING=OFF", "-DCMAKE_BUILD_TYPE=Debug",
                "-DLLVM_DIR=" + str(llvm.parent / "lib/cmake/llvm"),
                "-DCMAKE_C_COMPILER=" + str(llvm / "clang"),
                "-DCMAKE_CXX_COMPILER=" + record["compiler"]["path"]]
    if record.get("llvm_rtti") == "NO":
        required.append("-DCMAKE_CXX_FLAGS=-fno-rtti")
    elif record.get("llvm_rtti") != "YES":
        raise ValueError("producer LLVM RTTI configuration is missing")
    if configure != required:
        raise ValueError("producer configuration is not bound to the selected source and compiler")
    if (commands[1]["argv"][:6] != [record["cmake"]["path"], "--build", str(build), "--target", "forge_core", "--parallel"]
            or Path(record["configuration"]["path"]) != build / "CMakeCache.txt"
            or Path(record["llvm_config"]["path"]) != llvm / "llvm-config"):
        raise ValueError("producer core build does not match the recorded configuration")
    link = commands[-1]["argv"]
    if (link[0] != record["compiler"]["path"] or str(root / "docs/research/cpu3d-sequences/lift_probe.cpp") not in link
            or record["core_archive"]["path"] not in link or link[-2:] != ["-o", record["probe"]["path"]]):
        raise ValueError("probe link is not bound to the recorded compiler, source, core and output")
    return record


def capture(args):
    output, llvm = args.output.resolve(), args.llvm_bin.resolve()
    if output.exists():
        raise ValueError("producer output must be a fresh directory")
    output.mkdir(parents=True)
    started = time.monotonic()
    record = {"schema": "forge.cpu3d-probe-build.v1", "status": "incomplete", "commands": [],
              "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "sources_before": sources(), "sources_after": None}

    def run(label, command):
        command = [str(value) for value in command]
        begin = time.monotonic()
        result = subprocess.run(command, capture_output=True, timeout=900, check=False)
        stdout, stderr = output / (label + ".stdout"), output / (label + ".stderr")
        stdout.write_bytes(result.stdout)
        stderr.write_bytes(result.stderr)
        record["commands"].append({"label": label, "argv": command,
            "exit_code": result.returncode, "elapsed_seconds": time.monotonic() - begin,
            "stdout": {"path": str(stdout), **identity(stdout)},
            "stderr": {"path": str(stderr), **identity(stderr)}})
        if result.returncode:
            raise ValueError(f"{label} failed: {result.stderr.decode()}")

    try:
        compiler = llvm / "clang++"
        record["cmake"] = {"path": str(args.cmake.resolve()), **identity(args.cmake.resolve()),
            "version": subprocess.check_output([args.cmake.resolve(), "--version"], text=True)}
        record["compiler"] = {"path": str(compiler), **identity(compiler),
            "version": subprocess.check_output([compiler, "--version"], text=True)}
        record["llvm_config"] = {"path": str(llvm / "llvm-config"), **identity(llvm / "llvm-config"),
            "version": subprocess.check_output([llvm / "llvm-config", "--version"], text=True)}
        rtti = subprocess.check_output([llvm / "llvm-config", "--has-rtti"], text=True).strip()
        if rtti not in ("YES", "NO"):
            raise ValueError("unrecognized selected LLVM RTTI configuration")
        record["llvm_rtti"] = rtti
        build = output / "core"
        command = [args.cmake.resolve(), "-S", ROOT, "-B", build, "-DFORGE_BUILD_CLI=OFF",
            "-DBUILD_TESTING=OFF", "-DCMAKE_BUILD_TYPE=Debug", "-DLLVM_DIR=" + str(llvm.parent / "lib/cmake/llvm"),
            "-DCMAKE_C_COMPILER=" + str(llvm / "clang"), "-DCMAKE_CXX_COMPILER=" + str(compiler)]
        if rtti == "NO":
            command.append("-DCMAKE_CXX_FLAGS=-fno-rtti")
        run("configure", command)
        run("build-core", [args.cmake.resolve(), "--build", build, "--target", "forge_core", "--parallel", str(args.jobs)])
        archive = build / "libforge_core.a"
        record["core_archive"] = {"path": str(archive), **identity(archive)}
        config = build / "CMakeCache.txt"
        record["configuration"] = {"path": str(config), **identity(config)}
        flags = shlex.split(subprocess.check_output([llvm / "llvm-config", "--ldflags", "--libs",
            "debuginfodwarf", "object", "transformutils", "core", "x86disassembler", "x86desc", "x86info",
            # HOST.1 made native target/ABI resolution a core dependency. Match
            # the accepted supplemental managed-process caller's component set.
            "analysis", "irreader", "asmparser", "aarch64codegen", "aarch64desc", "aarch64info",
            "--system-libs"], text=True))
        if args.xml2_library:
            if flags.count("-lxml2") != 1:
                raise ValueError("explicit XML library substitution requires one llvm-config -lxml2 flag")
            flags = [str(args.xml2_library.resolve()) if flag == "-lxml2" else flag for flag in flags]
        probe = output / "lift_probe"
        command = [compiler, "-std=c++20", "-g", "-I" + str(ROOT / "compiler/src"),
            "-I" + str(ROOT / "runtime/include"), "-isystem", llvm.parent / "include"]
        if rtti == "NO":
            command.append("-fno-rtti")
        command.extend([PROBE, archive, *flags, "-o", probe])
        run("link-probe", command)
        record["probe"] = {"path": str(probe), **identity(probe)}
        record["sources_after"] = sources()
        if record["sources_after"] != record["sources_before"]:
            raise ValueError("source files changed during the producer build")
        record["status"] = "passed"
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        record.update(status="failed", failure=str(error))
    finally:
        record["elapsed_seconds"] = time.monotonic() - started
        (output / "build-record.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cmake", required=True, type=Path)
    parser.add_argument("--llvm-bin", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--xml2-library", type=Path, help="Explicit local replacement for llvm-config's -lxml2")
    parser.add_argument("--jobs", type=int, default=4)
    options = parser.parse_args()
    if not 1 <= options.jobs <= 32:
        parser.error("jobs must be between 1 and 32")
    result = capture(options)
    print(json.dumps({"status": result["status"], "output": str(options.output)}))
    raise SystemExit(result["status"] != "passed")
