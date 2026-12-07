#!/usr/bin/env python3
"""Capture bounded native resource experiments; no Forge execution is implied."""

import argparse
import ctypes
from datetime import datetime, timezone
import hashlib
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
sys.path.insert(0, str(HERE.parent))
from evidence_revisions import History, sha256  # noqa: E402

BASELINE = "9f19919e39b1c236339aaa8182a42477f34cd2a6"
FILES = [(HERE / name).relative_to(ROOT).as_posix()
         for name in ("capture.py", "windows.c", "posix.c", "retention.cpp")]
FILES += ["docs/research/evidence_revisions.py",
          "docs/research/runtime-component-sourcing/windows_reference.py"]
POSIX = {
    "duplicate-position": "IO-R01", "independent-open": "IO-R02",
    "close-one-reference": "IO-R03", "native-number-replacement": "IO-R06",
    "mapping-after-close": "IO-R07", "pipe-final-writer-eof": "IO-R08",
    "shared-status-local-descriptor-flags": "IO-R09", "posix-fdopen-ownership": "IO-R11",
    "native-process-retirement": "IO-R12", "native-socket-final-close": "IO-R13",
    "native-limit-and-rollback": "IO-R14",
}
WINDOWS = {
    "duplicate-position": "IO-R01", "independent-open": "IO-R02",
    "close-one-reference": "IO-R03", "reduced-file-rights": "IO-R04",
    "closed-null-pseudo-wrong-type": "IO-R05", "handle-reuse-observation": "IO-R06",
    "mapping-after-close": "IO-R07", "pipe-final-writer-eof": "IO-R08",
    "event-after-original-close": "IO-R10", "ucrt-handle-transfer": "IO-R11",
    "native-process-retirement": "IO-R12", "winsock-specific-close": "IO-R13",
    "failed-duplication-preserves-source": "IO-R14",
}
MODEL = {
    "model-retained-reference": "IO-R15", "model-raw-id-negative-control": "IO-R15",
    "model-publication-rollback": "IO-R14",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def windows_helper():
    path = ROOT / "docs/research/runtime-component-sourcing/windows_reference.py"
    spec = importlib.util.spec_from_file_location("resource_windows_identity", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_rows(text, expected):
    rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    require(len(rows) == len(expected), "missing or extra observation rows")
    require({row["name"]: row["id"] for row in rows} == expected,
            "unexpected, duplicated or mismatched scenario identity")
    require(all(row.get("passed") is True and isinstance(row.get("facts"), dict) for row in rows),
            "a semantic assertion failed or lacks structured observations")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-platform", required=True, choices=("windows", "darwin", "linux"))
    parser.add_argument("--expected-revision", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cc")
    parser.add_argument("--cxx")
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="local development only; receipt is not committed-source qualification")
    args = parser.parse_args()
    output = args.output.resolve()
    require(not output.exists(), "output directory must be new; historical receipts are never overwritten")
    output.mkdir(parents=True)
    receipt = {
        "schema": "forge.guest-resource-qualification.v2", "audited_baseline": BASELINE,
        "status": "incomplete", "scope": "standalone native mechanism and lifetime model; not Forge execution",
        "started_utc": datetime.now(timezone.utc).isoformat(), "commands": [],
        "expected_source_revision": args.expected_revision,
        "host": {"system": platform.system(), "release": platform.release(), "version": platform.version(),
                 "machine": platform.machine(), "python": platform.python_version(),
                 "pointer_bytes": struct.calcsize("P")},
        "hosted": {key: os.environ.get(key) for key in
                   ("GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT",
                    "GITHUB_JOB", "RUNNER_OS", "RUNNER_ARCH", "ImageOS", "ImageVersion")},
        "sanitized": args.sanitize,
    }

    def run(label, command, cwd=ROOT, allowed=(0,), environment=None, timeout=60):
        argv = [str(value) for value in command]
        row = {"label": label, "argv": argv, "cwd": str(cwd), "timeout_seconds": timeout,
               "environment": environment or {}}
        receipt["commands"].append(row)
        start = time.monotonic()
        print("+ " + label, flush=True)

        try:
            completed = subprocess.run(argv, cwd=cwd, env={**os.environ, **(environment or {})},
                                       capture_output=True, text=True, timeout=timeout, check=False)
            row.update(exit_code=completed.returncode, stdout=completed.stdout, stderr=completed.stderr)
            require(completed.returncode in allowed, f"{label} failed: {completed.stderr}")
            return completed.stdout
        except subprocess.TimeoutExpired as error:
            row.update(timed_out=True, stdout=(error.stdout or b"").decode(errors="replace"),
                       stderr=(error.stderr or b"").decode(errors="replace"))
            raise
        finally:
            row["elapsed_seconds"] = time.monotonic() - start

    try:
        require(platform.system().lower() == args.expect_platform, "unexpected native operating system")
        require(struct.calcsize("P") == 8, "64-bit capture interpreter required")
        sdk_path = None

        if args.expect_platform == "darwin":
            require(platform.machine() == "arm64", "Darwin qualification requires native ARM64")
            require(run("native-translation", ["sysctl", "-in", "sysctl.proc_translated"],
                        allowed=(0, 1)).strip() != "1", "Rosetta is not native Darwin ARM64")
            receipt["host"]["page_size"] = os.sysconf("SC_PAGE_SIZE")
            run("darwin-os", ["sw_vers"])
            run("darwin-sdk", ["xcrun", "--sdk", "macosx", "--show-sdk-version"])
            sdk_output = run("darwin-sdk-path", ["xcrun", "--sdk", "macosx", "--show-sdk-path"])
            sdk_path = sdk_output.strip()
            require(sdk_path and sdk_output.splitlines() == [sdk_path] and
                    Path(sdk_path).is_absolute() and Path(sdk_path).is_dir(),
                    "selected macOS SDK path is not an available absolute directory")
            receipt["host"]["sdk_path"] = sdk_path
        elif args.expect_platform == "windows":
            require(platform.machine().lower() in ("amd64", "x86_64"), "x64 Windows required")
            require(not args.sanitize, "this MSVC reference profile does not claim sanitizer coverage")
            helper = windows_helper()
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            directory = helper.system_directory(kernel32)
            receipt["host"]["windows"] = helper.windows_identity(directory)
            receipt["host"]["sdk"] = os.environ.get("WindowsSDKVersion")
            receipt["host"]["vc_tools"] = os.environ.get("VCToolsVersion")
        else:
            receipt["host"]["page_size"] = os.sysconf("SC_PAGE_SIZE")

        history = History(ROOT)
        revision = history.commit("HEAD")
        receipt["source_revision"] = revision
        require(revision == args.expected_revision, "checkout does not match requested source revision")
        source_files = {name: sha256((ROOT / name).read_bytes()) for name in FILES}
        receipt["source_files"] = source_files
        changed = [name for name, digest in source_files.items()
                   if history.object_id(revision, name) is None or sha256(history.read(revision, name)) != digest]
        receipt["dirty_source_files"] = changed
        receipt["committed_source"] = not changed
        require(not changed or args.allow_dirty, "producer files differ from HEAD; commit before qualification")

        windows = args.expect_platform == "windows"
        cc = args.cc or ("cl" if windows else "cc")
        cxx = args.cxx or ("cl" if windows else "c++")
        require(shutil.which(cc) is not None and shutil.which(cxx) is not None, "native C/C++ compilers required")
        run("c-compiler", [cc] if windows else [cc, "--version"], allowed=(0, 2) if windows else (0,))
        run("cxx-compiler", [cxx] if windows else [cxx, "--version"], allowed=(0, 2) if windows else (0,))
        environment = ({"UBSAN_OPTIONS": "halt_on_error=1:print_stacktrace=1",
                        "ASAN_OPTIONS": os.environ.get("ASAN_OPTIONS", ""),
                        "LSAN_OPTIONS": os.environ.get("LSAN_OPTIONS", "")}
                       if args.sanitize else {})
        receipt["sanitizer_options"] = environment
        receipt["sanitizer_scope"] = ("both original fixture translation units and their executed paths; "
                                      "system libraries and Forge are not instrumented" if args.sanitize else "none")
        receipt["observations"] = []
        receipt["binaries"] = {}

        for label, source, expected in (("native", "windows.c" if windows else "posix.c", WINDOWS if windows else POSIX),
                                        ("model", "retention.cpp", MODEL)):
            directory = output / label
            directory.mkdir()
            binary = directory / ("fixture.exe" if windows else "fixture")
            compiler = cxx if label == "model" else cc

            if windows:
                flags = ["/nologo", "/W4", "/WX", "/O2", "/MD",
                         "/std:c++20" if label == "model" else "/std:c11"]

                if label == "model":
                    flags += ["/EHsc"]

                command = [compiler, *flags, str(HERE / source), "/Fe:" + str(binary)]

                if label == "native":
                    command += ["Ws2_32.lib"]
            else:
                flags = ["-std=c++20" if label == "model" else "-std=c11", "-Wall", "-Wextra", "-Werror", "-g"]

                if args.expect_platform == "darwin":
                    flags += ["-isysroot", sdk_path]

                if label == "model":
                    flags += ["-pthread"]

                flags += (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
                          if args.sanitize else ["-O2"])
                command = [compiler, *flags, HERE / source, "-o", binary]

            run(label + "-compile", command, cwd=directory, timeout=120)
            receipt["binaries"][label] = {"sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
                                          "bytes": binary.stat().st_size}

            if windows:
                receipt["binaries"][label].update(helper.pe_identity(binary))
            elif args.expect_platform == "darwin":
                require(run(label + "-architecture", ["lipo", "-archs", binary]).strip() == "arm64",
                        "research executable is not native arm64")

            text = run(label + "-execute", [binary], cwd=directory, environment=environment, timeout=30)
            receipt["observations"].extend({**row, "fixture": label} for row in validate_rows(text, expected))

            if windows and label == "native":
                runtime_path = Path((directory / "runtime-module.txt").read_bytes().decode("utf-16-le"))
                receipt["ucrt"] = {"loaded_path": str(runtime_path), "sha256": sha256(runtime_path.read_bytes()),
                                    "file_version": helper.file_version(runtime_path, helper.system_directory(kernel32)),
                                    "profile": "MSVC x64 /MD; dynamically loaded ucrtbase.dll"}

        receipt["status"] = "passed" if receipt["committed_source"] else "passed-uncommitted-development"
    except Exception as error:
        receipt["status"] = "failed"
        receipt["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        receipt["finished_utc"] = datetime.now(timezone.utc).isoformat()
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
