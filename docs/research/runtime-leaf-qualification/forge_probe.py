#!/usr/bin/env python3
"""Execute the unchanged Forge checked strcmp service in an isolated native harness.

Build inputs come from the existing runtime CMake target. This neither builds the
Forge compiler nor translates/adopts an upstream guest provider. No download is
performed. All generated files belong to a new disposable output directory.
"""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REFERENCE_DIR = HERE.parent / "runtime-component-sourcing"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verified_corpus():
    producer = REFERENCE_DIR / "windows_reference.py"
    spec = importlib.util.spec_from_file_location("rtp1a_reference", producer)
    reference_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference_module)
    reference_path = REFERENCE_DIR / "windows-reference.json"
    reference = json.loads(reference_path.read_text(encoding="utf-8"))
    source = reference["source"]
    if reference["status"] != "passed" or source["expected_sha"] != source["checked_out_sha"]:
        raise ValueError("invalid retained Windows reference identity")
    source_bytes = producer.read_bytes()
    lf_bytes = source_bytes.replace(b"\r\n", b"\n")
    forms = {"lf": digest(lf_bytes), "crlf": digest(lf_bytes.replace(b"\n", b"\r\n"))}
    if source["script_sha256"] not in forms.values():
        raise ValueError("retained Windows producer does not match local LF/CRLF source")
    inputs = bytearray()
    expected = []
    for left, right in reference_module.corpus():
        for value in (left, right):
            inputs.extend(struct.pack("<I", len(value)))
            inputs.extend(value)
        raw = reference_module.unsigned_difference(left, right)
        expected.append((raw > 0) - (raw < 0))
    output = b"".join(struct.pack("<i", value) for value in expected)
    observed = reference["observations"]
    if len(expected) != 65590 or observed["cases"] != 65590:
        raise ValueError("incorrect corpus count")
    if digest(inputs) != observed["input_vector_sha256"]:
        raise ValueError("retained Windows input vector mismatch")
    if digest(output) != observed["result_vector_sha256"]:
        raise ValueError("reconstructed result vector is not the captured Windows vector")
    identity = {
        "record": str(reference_path.relative_to(ROOT)),
        "record_sha256": digest(reference_path.read_bytes()),
        "source_commit": source["checked_out_sha"],
        "producer_source_forms": forms,
        "captured_producer_sha256": source["script_sha256"],
        "input_vector_sha256": digest(inputs),
        "result_vector_sha256": digest(output),
        "reconstruction": "sign of first unequal unsigned-byte difference; used only after full captured-vector digest equality",
    }
    return bytes(inputs), expected, identity


def runtime_sources():
    definition = (ROOT / "runtime/CMakeLists.txt").read_text()
    match = re.search(r"add_library\(forge_runtime STATIC\s+(.*?)\)", definition, re.DOTALL)
    if not match:
        raise ValueError("cannot find canonical runtime target source list")
    paths = [ROOT / "runtime" / item for item in match.group(1).split()]
    if not paths or any(not path.is_file() or path.suffix != ".cpp" for path in paths):
        raise ValueError("runtime source list is not a literal C++ file list")
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cxx", default=os.getenv("CXX", "c++"))
    parser.add_argument("--cmake", default="cmake")
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    commands = []

    def run(command, env=None):
        completed = subprocess.run([str(value) for value in command], cwd=ROOT, text=True,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        commands.append({"argv": [str(value) for value in command], "exit": completed.returncode,
                         "transcript_sha256": digest(completed.stdout.encode())})
        with (output / "transcript.txt").open("a", encoding="utf-8") as transcript:
            transcript.write(json.dumps(commands[-1]) + "\n" + completed.stdout + "\n")
        if completed.returncode:
            raise RuntimeError(f"command failed ({completed.returncode}): {command[0]}\n{completed.stdout[-6000:]}")
        return completed.stdout

    inputs, expected, reference = verified_corpus()
    (output / "corpus.bin").write_bytes(inputs)
    compiler = run([args.cxx, "--version"]).strip()
    source_paths = runtime_sources()
    identities = {str(path.relative_to(ROOT)): digest(path.read_bytes()) for path in
                  [ROOT / "runtime/CMakeLists.txt", HERE / "forge_probe.cpp", Path(__file__),
                   *source_paths, *sorted((ROOT / "runtime/include").rglob("*.h")),
                   *sorted((ROOT / "runtime/src").rglob("*.h"))]}
    cmake = shutil.which(args.cmake)
    cxx = shutil.which(args.cxx)
    if cxx is None:
        raise FileNotFoundError(args.cxx)
    variants = {}
    flags = ["-std=c++20", "-fno-builtin", "-fno-lto", "-pthread"]
    cmake_platform = []
    sdk = None
    if platform.system() == "Darwin":
        sdk_path = run(["xcrun", "--sdk", "macosx", "--show-sdk-path"]).strip()
        if not Path(sdk_path).is_dir():
            raise FileNotFoundError(f"selected macOS SDK does not exist: {sdk_path}")
        sdk = {
            "path": sdk_path,
            "version": run(["xcrun", "--sdk", "macosx", "--show-sdk-version"]).strip(),
            "build_version": run(["xcrun", "--sdk", "macosx", "--show-sdk-build-version"]).strip(),
        }
        # An absolute Apple clang++ driver does not necessarily infer the SDK.
        # Keep CMake's runtime compilation and this direct harness link coherent.
        flags.extend(["-isysroot", sdk_path])
        cmake_platform.append(f"-DCMAKE_OSX_SYSROOT={sdk_path}")
    sanitizer = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                 "-fno-omit-frame-pointer"] if args.sanitize else []
    for optimization in ["O0", "O2"]:
        directory = output / optimization
        directory.mkdir()
        executable = directory / "forge-probe"
        if cmake:
            build = directory / "build"
            run([cmake, "-S", ROOT, "-B", build, "-DFORGE_RUNTIME_ONLY=ON",
                 "-DBUILD_TESTING=OFF", "-DCMAKE_BUILD_TYPE=Debug",
                 f"-DCMAKE_CXX_COMPILER={cxx}",
                 f"-DCMAKE_CXX_FLAGS_DEBUG=-{optimization} -g -fno-lto",
                 f"-DFORGE_ENABLE_SANITIZERS={'ON' if args.sanitize else 'OFF'}",
                 *cmake_platform])
            run([cmake, "--build", build, "--target", "forge_runtime", "--parallel", "2"])
            archives = list(build.rglob("libforge_runtime.a"))
            if len(archives) != 1:
                raise ValueError("expected exactly one runtime archive")
            link_inputs = archives
        else:
            # The fallback consumes the actual CMake target list, not a maintained duplicate.
            link_inputs = source_paths
        command = [cxx, *flags, f"-{optimization}", *sanitizer, "-I", ROOT / "runtime/include",
                   "-I", ROOT, HERE / "forge_probe.cpp", *link_inputs, "-o", executable]
        run(command)
        stdout = run([executable, output / "corpus.bin", directory / "result.bin"])
        records = [json.loads(line) for line in stdout.splitlines()]
        actual_bytes = (directory / "result.bin").read_bytes()
        if len(actual_bytes) != 65590 * 4:
            raise ValueError("truncated result vector")
        actual = struct.unpack("<65590i", actual_bytes)
        exact = sum(a != b for a, b in zip(actual, expected))
        sign = sum(((a > 0) - (a < 0)) != b for a, b in zip(actual, expected))
        if exact or len(records) != 15 or records[0]["managed_corpus_cases"] != 65590:
            raise ValueError("Forge comparison or boundary coverage mismatch")
        variants[optimization] = {
            "status": "passed", "executable_sha256": digest(executable.read_bytes()),
            "cases": len(actual), "exact_mismatches_with_windows": exact,
            "sign_mismatches_with_windows": sign,
            "result_vector_sha256": digest(actual_bytes),
            "state": records[0], "boundary_cases": records[1:],
        }
    if variants["O0"]["boundary_cases"] != variants["O2"]["boundary_cases"]:
        raise ValueError("optimization changed checked boundary behavior")
    receipt = {
        "schema_version": 1, "probe": "RTP.2a actual Forge checked strcmp service",
        "status": "passed", "source_commit": run(["git", "rev-parse", "HEAD"]).strip(),
        "host": {"platform": platform.platform(), "machine": platform.machine(),
                 "python": platform.python_version(), "compiler": compiler, "sdk": sdk},
        "build_route": "CMake FORGE_RUNTIME_ONLY" if cmake else "direct canonical runtime target source list",
        "sanitizers": {"enabled": args.sanitize,
                       "ASAN_OPTIONS": os.getenv("ASAN_OPTIONS"),
                       "scope": "all Forge runtime translation units and this harness; not host libc"},
        "source_sha256": identities, "reference": reference,
        "variants": variants, "commands": commands,
        "scope": [
            "Native harness invokes the unchanged C adapter during a real managed process invocation",
            "The complete corpus compares checked guest addresses backed by immutable host storage",
            "Guest errno sentinel uses test-private managed Windows state; guest last error uses its public API",
            "Boundary cases use standalone registered mappings, including discontiguous host backing",
            "No PE translation, generated guest ABI, upstream provider, DLL admission, or concurrency is exercised",
            "Linux results are Linux-host runtime-service results, not Darwin qualification",
        ],
    }
    (output / "forge-evidence.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"output": str(output), "status": "passed", "variants": {
        key: {"cases": value["cases"], "exact_mismatches": value["exact_mismatches_with_windows"],
              "boundaries": len(value["boundary_cases"])} for key, value in variants.items()}}))


if __name__ == "__main__":
    main()
