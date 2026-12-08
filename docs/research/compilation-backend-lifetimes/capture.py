"""Bounded BUILD.1a object comparison using BUILD.0's observer and generator.

This is opt-in research orchestration, not a new compiler mode or observer.
Both drivers must be built from clean committed sources in Release mode.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[3]
HARNESS = ROOT / "tests/benchmarks/compilation"
sys.path.insert(0, str(HARNESS))
from measure import measure
from run import qualify
from workloads import Workload, build


WORKLOADS = (("large-body", 1000), ("wide", 3000), ("dense", 1000),
             ("deep", 3000), ("large-body", 10000))


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            value.update(chunk)
    return value.hexdigest()


def write(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
    temporary.replace(path)


def command(argv, timeout=30):
    result = subprocess.run([str(arg) for arg in argv], capture_output=True, text=True,
                            timeout=timeout, check=False)
    return {"argv": [str(arg) for arg in argv], "returncode": result.returncode,
            "stdout": result.stdout, "stderr": result.stderr}


def cache_configuration(text, root):
    selected = {key: re.search(r"^" + key + r":[^=\n]+=(.*)$", text, re.MULTILINE)
                for key in ("CMAKE_C_COMPILER", "CMAKE_CXX_COMPILER", "CMAKE_CXX_FLAGS",
                            "CMAKE_CXX_FLAGS_RELEASE", "FORGE_ENABLE_SANITIZERS", "LLVM_DIR",
                            "CMAKE_HOME_DIRECTORY", "CMAKE_COMMAND", "CMAKE_BUILD_TYPE")}
    if not all(selected.values()):
        raise ValueError("incomplete compiler configuration")
    configuration = {key: match.group(1) for key, match in selected.items()}
    if Path(configuration.pop("CMAKE_HOME_DIRECTORY")).resolve() != root:
        raise ValueError("driver build tree does not belong to the declared source checkout")
    if configuration["CMAKE_BUILD_TYPE"] != "Release" or configuration["FORGE_ENABLE_SANITIZERS"] != "OFF":
        raise ValueError("resource comparison requires unsanitized Release compilation")
    return configuration


def source_identity(root, driver):
    if driver != driver.parent.parent / "tests/compilation_scalability_driver":
        raise ValueError("select the standard compilation_scalability_driver target path")
    status = command(["git", "-C", root, "status", "--porcelain=v1"])
    revision = command(["git", "-C", root, "rev-parse", "HEAD"])
    if status["returncode"] or status["stdout"] or revision["returncode"]:
        raise ValueError("a clean committed checkout is required: " + str(root))
    paths = command(["git", "-C", root, "ls-files", "compiler", "cli", "cmake",
                     "runtime/include", "tests/benchmarks/compilation", "tests/CMakeLists.txt",
                     "CMakeLists.txt", "CMakePresets.json"])
    if paths["returncode"]:
        raise ValueError("cannot inventory compiler sources")
    cache = driver.parent.parent / "CMakeCache.txt"
    text = cache.read_text()
    configuration = cache_configuration(text, root)
    sources = {name: digest(root / name) for name in paths["stdout"].splitlines()}
    cmake = Path(configuration["CMAKE_COMMAND"])
    build_command = command([cmake, "--build", driver.parent.parent, "--target",
                             "compilation_scalability_driver", "forge_startup", "--clean-first",
                             "--parallel", "2"], timeout=300)
    # Retain unsuccessful build output too; no timed cell has started yet.
    if build_command["returncode"]:
        error = ValueError("clean driver build failed: " + str(root))
        error.build = build_command
        raise error
    for name, expected in sources.items():
        if digest(root / name) != expected:
            raise ValueError("source changed while rebuilding driver: " + name)
    text = cache.read_text()
    if cache_configuration(text, root) != configuration:
        raise ValueError("compiler configuration changed during clean rebuild")
    return {"root": str(root), "revision": revision["stdout"].strip(),
            "git_status": status, "driver": str(driver), "driver_sha256": digest(driver),
            "source_sha256": sources,
            "cmake_cache_sha256": digest(cache), "cmake_cache": text,
            "compiler_configuration": configuration,
            "clean_build": build_command, "cmake_sha256": digest(cmake),
            "cmake_version": command([cmake, "--version"]),
            "diagnostic_contract": (root / "compiler/src/diagnostics.def").read_text()}


def verify_identity(record):
    if digest(record["driver"]) != record["driver_sha256"]:
        raise ValueError("driver changed during capture")
    for name, expected in record["source_sha256"].items():
        if digest(Path(record["root"]) / name) != expected:
            raise ValueError("compiler source changed during capture: " + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline-source", "candidate-source", "baseline-driver", "candidate-driver",
                 "llvm-bin", "startup", "runtime", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    if args.repetitions not in range(1, 4) or args.out.exists():
        parser.error("use 1..3 repetitions and a fresh output directory")
    for name, value in vars(args).items():
        if isinstance(value, Path):
            setattr(args, name, value.resolve())
    args.out.mkdir(parents=True)
    configuration = {"mode": "object", "interval": 0.02, "timeout": 30,
                     "memory_limit_mib": 4096, "repetitions": args.repetitions,
                     "build_configuration": "Release"}
    cells = []
    for family, target in WORKLOADS:
        for repetition in range(1, args.repetitions + 1):
            optimizations = ("O0", "O2") if repetition % 2 else ("O2", "O0")
            roles = ("baseline", "candidate") if repetition % 2 else ("candidate", "baseline")
            for optimization in optimizations:
                for role in roles:
                    cells.append({"id": f"{role}-{family}-{target}-{optimization}-r{repetition}",
                                  "workload": f"{family}-{target}", "family": family,
                                  "target": target, "optimization": optimization,
                                  "repetition": repetition, "role": role, "status": "not-run"})
    write(args.out / "plan.json", {"schema": "forge.backend-lifetimes-plan.v1",
                                  "configuration": configuration, "cells": cells})
    outcomes = []
    manifest = {"schema": "forge.backend-lifetimes-capture.v1", "mode": "object",
                "native_guest_qualification": False,
                "started_utc": datetime.now(timezone.utc).isoformat(),
                "platform": platform.platform(), "architecture": platform.machine(),
                "python": sys.version, "configuration": configuration,
                "capture_root": str(args.out), "llvm_bin": str(args.llvm_bin),
                "archive_paths": {"startup": str(args.startup), "runtime": str(args.runtime)},
                "invocation": [sys.executable, *sys.argv],
                "producer_sha256": {str(path.relative_to(ROOT)): digest(path)
                                    for path in [Path(__file__), HARNESS / "measure.py",
                                                 HARNESS / "workloads.py", HARNESS / "run.py"]}}
    try:
        manifest["sources"] = {}
        for role in ("baseline", "candidate"):
            manifest["sources"][role] = source_identity(
                getattr(args, role + "_source"), getattr(args, role + "_driver"))
            write(args.out / "manifest.json", manifest)
        if (manifest["sources"]["baseline"]["compiler_configuration"]
                != manifest["sources"]["candidate"]["compiler_configuration"]):
            raise ValueError("baseline/candidate compiler configurations differ")
        tools = ("llvm-config", "clang", "llvm-mc", "lld-link", "opt", "llc")
        manifest["tools"] = [{"path": str(args.llvm_bin / name),
                               "sha256": digest(args.llvm_bin / name),
                               **command([args.llvm_bin / name, "--version"])} for name in tools]
        if any(row["returncode"] for row in manifest["tools"]) or (
                manifest["tools"][0]["stdout"].strip() != "23.1.5"):
            raise ValueError("comparison requires the selected LLVM23.1.5 tools")
        manifest["unused_object_mode_archives"] = {
            str(path): digest(path) for path in (args.startup, args.runtime)}
        manifest["host"] = command(["uname", "-a"])
        manifest["load_before"] = list(os.getloadavg())
        write(args.out / "manifest.json", manifest)
        workloads = {}
        for family, target in WORKLOADS:
            name = f"{family}-{target}"
            image, facts = build(Workload(family, target), args.out / "inputs" / name,
                                 args.llvm_bin / "llvm-mc", args.llvm_bin / "lld-link")
            write(image.parent / "workload.json", facts)
            workloads[name] = (image, facts)
        (args.out / "objects").mkdir()
        for cell in cells:
            image, facts = workloads[cell["workload"]]
            if digest(image) != facts["pe"]["sha256"]:
                raise ValueError("immutable workload changed before trial")
            directory = args.out / "runs" / cell["id"]
            output = directory / "work/program"
            argv = [getattr(args, cell["role"] + "_driver"), image, output,
                    args.llvm_bin / "opt", args.llvm_bin / "llc", args.startup, args.runtime,
                    cell["optimization"], "object"]
            receipt = measure(argv, directory, timeout=configuration["timeout"],
                              interval=configuration["interval"],
                              memory_limit=configuration["memory_limit_mib"] * 1024 ** 2)
            outcome = qualify(receipt, (directory / "stderr.txt").read_text(), facts,
                              "object", cell["optimization"])
            row = {**cell, **outcome, "mode": "object", "receipt": receipt,
                   "input_sha256": facts["pe"]["sha256"]}
            if output.is_file():
                row.update(output_sha256=digest(output), output_bytes=output.stat().st_size)
                retained = args.out / "objects" / (row["output_sha256"] + ".o")
                if not retained.exists():
                    shutil.copyfile(output, retained)
                row["retained_output"] = str(retained.relative_to(args.out))
                if receipt["returncode"] or row["output_bytes"] != row["profile"]["counts"]["native_object_bytes"]:
                    row["validation_errors"].append("output contradicts compiler outcome or byte count")
            elif row["status"] == "passed":
                row["validation_errors"].append("successful compilation produced no object")
            if row["validation_errors"]:
                row["status"] = "measurement-error"
            write(directory / "receipt.json", row)
            outcomes.append(row)
            write(args.out / "results.json", outcomes)
            shutil.rmtree(directory / "work")
            print(cell["id"], row["status"], flush=True)
        for record in manifest["sources"].values():
            verify_identity(record)
        for tool in manifest["tools"]:
            if digest(tool["path"]) != tool["sha256"]:
                raise ValueError("tool changed during capture")
        for name, expected in manifest["producer_sha256"].items():
            if digest(ROOT / name) != expected:
                raise ValueError("capture producer changed during capture: " + name)
        manifest["identity_rechecked_after_capture"] = True
        manifest["load_after"] = list(os.getloadavg())
        write(args.out / "manifest.json", manifest)
        errors = [row["id"] for row in outcomes if row["status"] != "passed"]
        write(args.out / "completion.json", {"status": "passed" if not errors else "failed",
                                             "expected_cells": len(cells), "observed_cells": len(outcomes),
                                             "failed_cells": errors, "native_guest_qualification": False})
        return int(bool(errors))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        write(args.out / "manifest.json", manifest)
        write(args.out / "completion.json", {"status": "blocked" if not outcomes else "interrupted",
                                             "expected_cells": len(cells), "observed_cells": len(outcomes),
                                             "error": str(error), "failed_build": getattr(error, "build", None),
                                             "native_guest_qualification": False})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
