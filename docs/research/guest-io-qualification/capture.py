#!/usr/bin/env python3
"""Capture one isolated IO.1b specimen; never imply Forge execution."""

import argparse
import ctypes
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREFIX = "docs/research/guest-io-qualification"
BASELINE = "2f27727a35f56a1d9977e38c3af7a4a58bffe594"
SCHEMA = "forge.guest-io-qualification.v1"
FIXTURES = {"windows": "windows.c", "darwin": "darwin.cpp", "model": "lifecycle.cpp"}
PREDICATES = {"windows": "windows_semantics.py", "darwin": "darwin_semantics.py",
              "model": "model_semantics.py"}
SANITIZER_ENVIRONMENT = {
    "ASAN_OPTIONS": "detect_leaks=0:halt_on_error=1:abort_on_error=0:exitcode=86",
    "UBSAN_OPTIONS": "halt_on_error=1:print_stacktrace=1:exitcode=87",
    "LSAN_OPTIONS": "",
}
sys.path.insert(0, str(HERE.parent))
from evidence_revisions import History, sha256  # noqa: E402


def require(condition, message):
    if not condition:
        raise ValueError(message)


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def invalid(value):
        raise ValueError(f"non-JSON number: {value}")

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


def same(left, right):
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
        right, sort_keys=True, allow_nan=False)


def module(path):
    spec = importlib.util.spec_from_file_location("io1b_" + path.stem, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def source_scope(kind):
    names = [f"{PREFIX}/{name}" for name in ("capture.py", FIXTURES[kind], PREDICATES[kind])]
    names.append("docs/research/evidence_revisions.py")
    if kind == "windows":
        names.append("docs/research/runtime-component-sourcing/windows_reference.py")
    return names


def rows(raw):
    result = [parse(line) for line in raw.splitlines() if line.strip()]
    require(result and all(type(item) is dict for item in result), "missing observation objects")
    return result


def build_command(kind, compiler, output, profile, sdk=None):
    source = ROOT / PREFIX / FIXTURES[kind]
    binary = output / ("fixture.exe" if kind == "windows" else "fixture")
    if kind == "windows":
        return [compiler, "/nologo", "/std:c11", "/W4", "/WX", "/O2", "/MD", "/Bv",
                str(source), "/Fe:" + str(binary)], binary
    flags = ["-std=c++20", "-Wall", "-Wextra", "-Werror", "-g", "-pthread"]
    if kind == "darwin":
        flags += ["-isysroot", sdk]
    flags += (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
               "-fno-omit-frame-pointer"] if profile == "sanitize" else ["-O2"])
    return [compiler, *flags, str(source), "-o", str(binary)], binary


def capture(args):
    output = args.output.resolve()
    require(not output.exists(), "output must be new; never overwrite a historical receipt")
    output.mkdir(parents=True)
    receipt = {
        "schema": SCHEMA, "baseline": BASELINE, "kind": args.kind, "profile": args.profile,
        "scope": "independent lifecycle model" if args.kind == "model" else "native reference mechanism",
        "status": "incomplete", "expected_source_revision": args.expected_revision,
        "started_utc": datetime.now(timezone.utc).isoformat(), "commands": [], "observations": [],
        "host": {"system": platform.system(), "release": platform.release(), "version": platform.version(),
                 "machine": platform.machine(), "python": platform.python_version(),
                 "pointer_bytes": struct.calcsize("P")},
        "source_root": str(ROOT), "output_directory": str(output),
        "hosted": {key: os.environ.get(key) for key in
                   ("GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT",
                    "GITHUB_JOB", "RUNNER_OS", "RUNNER_ARCH", "ImageOS", "ImageVersion")},
    }

    def run(label, argv, allowed=(0,), environment=None, timeout=60):
        receipt["failure_stage"] = label
        command = {"label": label, "argv": [str(item) for item in argv], "cwd": str(output),
                   "timeout_seconds": timeout, "environment": environment or {}}
        receipt["commands"].append(command)
        started = time.monotonic()
        print("+ " + label, flush=True)
        try:
            completed = subprocess.run(command["argv"], cwd=output, capture_output=True, text=True,
                                       env={**os.environ, **(environment or {})}, timeout=timeout)
            command.update(exit_code=completed.returncode, stdout=completed.stdout, stderr=completed.stderr)
            require(completed.returncode in allowed, f"{label} failed with exit {completed.returncode}")
            return completed.stdout
        except subprocess.TimeoutExpired as error:
            def decode(value):
                return value.decode(errors="replace") if isinstance(value, bytes) else (value or "")
            command.update(timed_out=True, stdout=decode(error.stdout), stderr=decode(error.stderr))
            raise
        finally:
            command["elapsed_seconds"] = time.monotonic() - started

    try:
        receipt["failure_stage"] = "source-admission"
        history = History(ROOT)
        revision = history.commit("HEAD")
        receipt["source_revision"] = revision
        require(revision == args.expected_revision, "checkout differs from requested producer revision")
        source_files = {path: sha256((ROOT / path).read_bytes()) for path in source_scope(args.kind)}
        receipt["source_files"] = source_files
        dirty = [path for path, digest in source_files.items()
                 if history.object_id(revision, path) is None or sha256(history.read(revision, path)) != digest]
        receipt["dirty_source_files"] = dirty
        receipt["committed_source"] = not dirty
        require(not dirty or args.allow_dirty, "commit producer files before qualified capture")
        receipt["failure_stage"] = "host-admission"
        require(struct.calcsize("P") == 8, "64-bit capture interpreter required")
        system = platform.system()
        sdk = None
        if args.kind == "windows":
            require(system == "Windows" and platform.machine().lower() in ("amd64", "x86_64"),
                    "native Windows x64 required")
            require(args.profile == "release", "MSVC reference profile has no sanitizer claim")
            helper = module(ROOT / "docs/research/runtime-component-sourcing/windows_reference.py")
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            directory = helper.system_directory(kernel32)
            ntdll = ctypes.WinDLL(str(directory / "ntdll.dll"))
            require(not hasattr(ntdll, "wine_get_version"), "Wine cannot qualify native Windows")
            receipt["host"]["windows"] = helper.windows_identity(directory)
            receipt["host"]["sdk"] = os.environ.get("WindowsSDKVersion", "").rstrip("\\")
            receipt["host"]["vc_tools"] = os.environ.get("VCToolsVersion")
            require(receipt["host"]["sdk"] == "10.0.26100.0" and
                    receipt["host"]["vc_tools"] == "14.44.35207", "unexpected Windows toolchain profile")
        elif args.kind == "darwin":
            require(system == "Darwin" and platform.machine() == "arm64", "native Darwin ARM64 required")
            translated = run("native-translation", ["sysctl", "-in", "sysctl.proc_translated"], allowed=(0, 1))
            require(translated.strip() != "1", "Rosetta cannot qualify native Darwin ARM64")
            run("darwin-os", ["sw_vers"])
            run("darwin-sdk", ["xcrun", "--sdk", "macosx", "--show-sdk-version"])
            sdk = run("darwin-sdk-path", ["xcrun", "--sdk", "macosx", "--show-sdk-path"]).strip()
            require(Path(sdk).is_absolute() and Path(sdk).is_dir(), "SDK path unavailable")
            receipt["host"]["sdk_path"] = sdk
            receipt["host"]["page_size"] = os.sysconf("SC_PAGE_SIZE")
        else:
            require(system == "Linux" and platform.machine() == "x86_64", "model profile is Linux x86_64")
            receipt["host"]["page_size"] = os.sysconf("SC_PAGE_SIZE")

        compiler = args.compiler or ("cl" if args.kind == "windows" else "c++")
        require(shutil.which(compiler), "compiler unavailable")
        receipt["compiler"] = compiler
        run("compiler", [compiler] if args.kind == "windows" else [compiler, "--version"],
            allowed=(0, 2) if args.kind == "windows" else (0,))
        environment = dict(SANITIZER_ENVIRONMENT) if args.profile == "sanitize" else {}
        receipt["instrumentation"] = {
            "sanitizers": ["address", "undefined"] if args.profile == "sanitize" else [],
            "translation_units": [f"{PREFIX}/{FIXTURES[args.kind]}"],
            "scope": "only the standalone fixture and executed paths; no Forge or system-library instrumentation",
            "environment": environment,
            "race_detector": False,
            "leak_detection_claim": False,
        }
        command, binary = build_command(args.kind, compiler, output, args.profile, sdk)
        run("build", command)
        receipt["binary"] = {"name": binary.name, "bytes": binary.stat().st_size,
                             "sha256": sha256(binary.read_bytes())}
        raw = run("execute", [binary], environment=environment)
        require(receipt["commands"][-1]["stderr"] == "", "fixture emitted diagnostics")
        receipt["observations"] = rows(raw)
        receipt["stdout_sha256"] = sha256(raw.encode())
        receipt["failure_stage"] = "semantic-validation"
        module(HERE / PREDICATES[args.kind]).validate(receipt["observations"])
        receipt["status"] = "passed"
        receipt.pop("failure_stage", None)
    except Exception as error:
        receipt["status"] = "failed"
        receipt["failure"] = f"{type(error).__name__}: {error}"
    finally:
        receipt["finished_utc"] = datetime.now(timezone.utc).isoformat()
        path = output / "receipt.json"
        path.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
        print(json.dumps({"status": receipt["status"], "receipt": str(path),
                          "failure": receipt.get("failure")}))
    return 0 if receipt["status"] == "passed" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=FIXTURES, required=True)
    parser.add_argument("--profile", choices=("release", "sanitize"), default="release")
    parser.add_argument("--expected-revision", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compiler")
    parser.add_argument("--allow-dirty", action="store_true", help="development only; not historical qualification")
    return capture(parser.parse_args())


if __name__ == "__main__":
    sys.exit(main())
