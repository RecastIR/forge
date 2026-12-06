#!/usr/bin/env python3
"""Opt-in Windows/UCRT and pinned Wine observation; no downloaded/retained DLLs.

Windows: run from a Visual Studio x64 developer environment, using SDK storage.
Wine: run inside Forge's pinned reference container and supply --wine.
This reuses the repository's existing child capture and Windows identity helpers.
"""

import argparse
import base64
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import shutil
import struct
import subprocess
import sys
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PRIMARY = ("empty", "single", "order", "duplicate", "growth", "independent", "shared", "reinitialize")
CHARACTERIZATION = ("register_during", "cross_register", "nested_same", "nested_registered",
                    "nested_other", "terminal")
SYMBOLS = ("_initialize_onexit_table", "_register_onexit_function", "_execute_onexit_table", "_errno")
PREFIX = "RTP2B_REFERENCE_ZLIB_BASE64="


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def load_previous_helpers():
    path = HERE.parent / "runtime-component-sourcing/windows_reference.py"
    spec = importlib.util.spec_from_file_location("rtp1a_windows_reference", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(command, **kwargs):
    result = subprocess.run([str(value) for value in command], capture_output=True,
                            text=True, timeout=120, **kwargs)
    if result.returncode:
        raise RuntimeError(f"command failed ({result.returncode}): {command}\n{result.stdout}\n{result.stderr}")
    return result.stdout + result.stderr


def exports(path):
    """Inspect only named export records in a bounded x64 PE; never dump code."""
    data = Path(path).read_bytes()
    offset, = struct.unpack_from("<I", data, 60)
    if data[:2] != b"MZ" or data[offset:offset + 4] != b"PE\0\0":
        raise ValueError(f"not a PE image: {path}")
    machine, count = struct.unpack_from("<HH", data, offset + 4)
    optional_size, = struct.unpack_from("<H", data, offset + 20)
    optional = offset + 24
    if machine != 0x8664 or struct.unpack_from("<H", data, optional)[0] != 0x20b:
        raise ValueError(f"not AMD64 PE32+: {path}")
    rows = [struct.unpack_from("<8sIIII", data, optional + optional_size + 40 * index)
            for index in range(count)]

    def position(rva, length=1):
        for _, virtual_size, start, raw_size, raw in rows:
            if start <= rva and rva + length <= start + min(virtual_size, raw_size):
                result = raw + rva - start
                if result + length <= len(data):
                    return result
        raise ValueError(f"unmapped export RVA {rva:#x} in {path}")

    def string(rva):
        start = position(rva)
        end = data.find(b"\0", start, min(start + 4096, len(data)))
        if end < 0:
            raise ValueError("unterminated export name")
        position(rva, end - start + 1)
        return data[start:end].decode("ascii")

    export_rva, export_size = struct.unpack_from("<II", data, optional + 112)
    if not export_rva:
        return {}
    directory = struct.unpack_from("<IIHHIIIIIII", data, position(export_rva, 40))
    base, functions, names, function_array, name_array, ordinal_array = directory[5:]
    found = {}
    for index in range(names):
        name_rva, = struct.unpack_from("<I", data, position(name_array + 4 * index, 4))
        name = string(name_rva)
        if name not in SYMBOLS:
            continue
        ordinal, = struct.unpack_from("<H", data, position(ordinal_array + 2 * index, 2))
        if ordinal >= functions:
            raise ValueError("export ordinal outside address table")
        rva, = struct.unpack_from("<I", data, position(function_array + 4 * ordinal, 4))
        row = {"ordinal": base + ordinal, "rva": rva}
        if export_rva <= rva < export_rva + export_size:
            row["forwarder"] = string(rva)
        found[name] = row
    return found


def runtime_file(path, wine):
    if wine:
        name = PureWindowsPath(path).name
        prefix = Path(os.environ["WINEPREFIX"]) / "drive_c/windows/system32"
        file = prefix / name.lower()
    else:
        file = Path(path)
    if not file.is_file():
        raise FileNotFoundError(f"cannot verify actually loaded module {path}: {file}")
    return {"path": path, "sha256": sha(file), "bytes": file.stat().st_size,
            "exports": exports(file)}


def identity(wine):
    if wine:
        return {"host": platform.platform(), "wine": run([wine, "--version"]).strip(),
                "reference_image": os.getenv("FORGE_REFERENCE_IMAGE"),
                "packages": run(["dpkg-query", "-W", "wine64", "libwine",
                                 "gcc-mingw-w64-x86-64-win32", "mingw-w64-x86-64-dev"]).splitlines()}
    if sys.platform != "win32" or struct.calcsize("P") != 8:
        raise RuntimeError("requires x64 Windows or explicit pinned Wine execution")
    helper = load_previous_helpers()
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    return helper.windows_identity(helper.system_directory(kernel32))


def inventory(wine):
    directory = (Path(os.environ["WINEPREFIX"]) / "drive_c/windows/system32" if wine else
                 Path(os.environ["SystemRoot"]) / "System32")
    observed = {}
    for name in ("msvcrt.dll", "msvcr80.dll", "msvcr90.dll", "msvcr100.dll",
                 "msvcr110.dll", "msvcr120.dll", "ucrtbase.dll"):
        path = directory / name
        observed[name] = ({"status": "present", "sha256": sha(path), "exports": exports(path)}
                          if path.is_file() else {"status": "not_present_at_system32"})
    if not wine:
        helper = load_previous_helpers()
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetProcAddress.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        kernel32.GetProcAddress.restype = ctypes.c_void_p
        kernel32.GetModuleHandleExW.argtypes = [ctypes.c_uint32, ctypes.c_void_p,
                                              ctypes.POINTER(ctypes.c_void_p)]
        kernel32.GetModuleHandleExW.restype = ctypes.c_int
        for name, row in observed.items():
            if row["status"] != "present":
                continue
            try:
                library = ctypes.WinDLL(str(directory / name), winmode=0x800)
            except OSError as error:
                row["load_status"] = "failed"
                row["load_error"] = str(error)
                continue
            row["load_status"] = "loaded"
            row["loaded_path"] = str(helper.module_path(kernel32, library._handle))
            row["resolved"] = {}
            for symbol in SYMBOLS:
                address = kernel32.GetProcAddress(library._handle, symbol.encode("ascii"))
                if not address:
                    row["resolved"][symbol] = {"status": "not_exported"}
                    continue
                owner = ctypes.c_void_p()
                if not kernel32.GetModuleHandleExW(6, address, ctypes.byref(owner)):
                    raise ctypes.WinError(ctypes.get_last_error())
                row["resolved"][symbol] = {"status": "resolved",
                                            "module": str(helper.module_path(kernel32, owner)),
                                            "rva": address - owner.value}
    return observed


def header_identities(wine):
    if wine:
        roots = [Path("/usr/x86_64-w64-mingw32/include")]
    else:
        sdk = Path(os.environ["UniversalCRTSdkDir"])
        roots = [sdk / "Include" / os.environ["UCRTVersion"] / "ucrt"]
    return [{"path": str(root / name), "sha256": sha(root / name)}
            for root in roots for name in ("corecrt_startup.h", "process.h")]


def compile_variants(output, wine, compiler):
    compiler = shutil.which(compiler or ("x86_64-w64-mingw32-gcc-win32" if wine else "cl"))
    if not compiler:
        raise RuntimeError("producer compiler unavailable; activate the x64 Visual Studio environment")
    build = output.parent / "reference-build"
    build.mkdir(exist_ok=False)
    source = HERE / "reference-fixture.c"
    commands, binaries = {}, {}
    for variant in ("O0", "O2"):
        binary = build / f"reference-{variant}.exe"
        if wine:
            command = [compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-static",
                       "-" + variant, "-Wl,--no-insert-timestamp", str(source), "-lversion", "-o", str(binary)]
        else:
            command = [compiler, "/nologo", "/W4", "/WX", "/TC", "/std:c11", "/MT",
                       "/Od" if variant == "O0" else "/O2", str(source), f"/Fe:{binary}",
                       f"/Fo:{build / (variant + '.obj')}", "/link", "/Brepro", "version.lib"]
        log = run(command, cwd=build)
        commands[variant] = {"argv": command, "log": log, "sha256": sha(binary),
                             "bytes": binary.stat().st_size}
        binaries[variant] = binary
    version_args = [compiler, "--version"] if wine else [compiler, "/Bv"]
    version = subprocess.run(version_args, capture_output=True, text=True, timeout=15)
    return {"path": compiler, "sha256": sha(compiler), "version_stdout": version.stdout,
            "version_stderr": version.stderr, "version_exit": version.returncode,
            "headers": header_identities(wine),
            "sdk": {name: os.getenv(name) for name in ("WindowsSDKVersion", "UCRTVersion", "VCToolsVersion")},
            "builds": commands}, binaries


def project(events):
    """Keep semantic events in order; module metadata is independently retained."""
    return [event for event in events if event["kind"] not in {"contract", "function"}]


def capture(args):
    if args.wine and args.source_manifest:
        manifest = json.loads(args.source_manifest.read_text())
        actual_sha = manifest["source_sha"]
        verification = "host workflow verified git revision and input hashes before read-only mount"
        if manifest["files"] != {name: sha(HERE / name) for name in
                                 ("reference.py", "reference-fixture.c")}:
            raise ValueError("host-verified source input hashes changed")
    else:
        actual_sha = run(["git", "rev-parse", "HEAD"], cwd=ROOT).strip()
        verification = "verified by local git rev-parse"
    if args.expected_source_sha and actual_sha != args.expected_source_sha:
        raise ValueError(f"source revision changed: {actual_sha}")
    sys.path.insert(0, str(ROOT / "tests/differential/reference"))
    from crt_streams import launch
    receipt = {"schema_version": 1, "status": "capturing", "probe": "RTP.2b UCRT table reference",
               "backend": "wine" if args.wine else "windows", "source_sha": actual_sha,
               "source_revision_verification": verification,
               "inputs": {name: sha(HERE / name) for name in ("reference.py", "reference-fixture.c")},
               "workflow": {name: os.getenv(name) for name in
                            ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_SHA", "GITHUB_EVENT_NAME")},
               "environment": identity(args.wine), "runtime_inventory": inventory(args.wine),
               "cases": {}, "runtime_files": {}}
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    producer, binaries = compile_variants(args.output, args.wine, args.compiler)
    receipt["producer"] = producer
    for variant, binary in binaries.items():
        for route in ("ucrtbase", "api-set"):
            for case in (*PRIMARY, *CHARACTERIZATION):
                key = f"{variant}/{route}/{case}"
                child = launch(binary, [route, case], args.wine, capture_output=True)
                events = [json.loads(line) for line in child.stdout.decode("utf-8").splitlines()]
                row = {"classification": "primary" if case in PRIMARY else "characterization",
                       "exit_code": child.returncode, "stderr": child.stderr.decode("utf-8", "backslashreplace"),
                       "stdout_bytes": len(child.stdout),
                       "stdout_sha256": hashlib.sha256(child.stdout).hexdigest(),
                       "events": events, "observation_sha256": digest(project(events)),
                       "complete": bool(events and events[-1]["kind"] == "complete")}
                if case == "terminal" and child.returncode == 37:
                    row["outcome"] = "expected_process_exit"
                elif child.returncode == 0 and row["complete"]:
                    row["outcome"] = "normal_return"
                else:
                    row["outcome"] = "abnormal_exit"
                row["expected_exit_code"] = 37 if case == "terminal" else 0
                row["expected_exit_observed"] = child.returncode == row["expected_exit_code"]
                receipt["cases"][key] = row
                # Write incrementally so a later environmental failure keeps evidence.
                for event in events:
                    if event["kind"] == "function":
                        path = event["module"]
                        file = runtime_file(path, args.wine)
                        entry = file["exports"].get(event["name"])
                        if entry and "forwarder" not in entry and entry["rva"] != event["rva"]:
                            raise ValueError("resolved function differs from owning module export")
                        if path in receipt["runtime_files"] and receipt["runtime_files"][path] != file:
                            raise ValueError("runtime identity changed during capture")
                        receipt["runtime_files"][path] = file
                args.output.write_text(json.dumps(receipt, indent=2) + "\n")
                kinds = [event["kind"] for event in events]
                if kinds.count("contract") != 1 or kinds.count("function") != 4:
                    raise ValueError(f"{key}: missing contract/function identity")
                if case in PRIMARY and (child.returncode != 0 or not row["complete"]):
                    raise ValueError(f"{key}: primary reference did not complete (exit {child.returncode})")
                if child.returncode == 0 and not row["complete"]:
                    raise ValueError(f"{key}: zero-exit child lacks a complete capture")
                # Each characterization has its own process. Its fault/terminal
                # outcome is evidence, never a successful API conformance result.
                # Keep capturing other cases after such an isolated abnormal exit.
    comparisons = []
    for route in ("ucrtbase", "api-set"):
        for case in (*PRIMARY, *CHARACTERIZATION):
            left = receipt["cases"][f"O0/{route}/{case}"]
            right = receipt["cases"][f"O2/{route}/{case}"]
            same = (left["exit_code"] == right["exit_code"] and
                    left["observation_sha256"] == right["observation_sha256"])
            comparisons.append({"route": route, "case": case, "O0_O2_equal": same})
    receipt["optimization_comparisons"] = comparisons
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    if not all(row["O0_O2_equal"] for row in comparisons):
        raise ValueError("baseline and optimized reference observations differ")
    abnormal = [name for name, row in receipt["cases"].items() if row["outcome"] == "abnormal_exit"]
    receipt["abnormal_characterizations"] = abnormal
    receipt["status"] = "observed_with_abnormal_characterizations" if abnormal else "observed"
    receipt["observation_sha256"] = digest({key: project(value["events"])
                                              for key, value in receipt["cases"].items()})
    receipt["limits"] = ["Windows-owned/host-owned table and callbacks, no Forge execution",
                         "Primary corpus respects explicit initialization/reinitialization requirements",
                         "Reentry and terminal cases are implementation characterization, not API guarantees",
                         "No forced Windows allocation failures or opaque table-field inspection",
                         "No production provider resolver, concurrent execution, exception or nonlocal transfer",
                         "Reference success establishes observations, not MinGW equivalence",
                         "Isolated characterization faults retain exact status and are not semantic passes"]
    return receipt


def print_receipt(receipt):
    payload = json.dumps(receipt, separators=(",", ":")).encode()
    print(PREFIX + base64.b64encode(zlib.compress(payload, 9)).decode(), flush=True)
    print(json.dumps({"status": receipt.get("status"), "cases": len(receipt.get("cases", {})),
                      "observation_sha256": receipt.get("observation_sha256")}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-source-sha")
    parser.add_argument("--wine")
    parser.add_argument("--source-manifest", type=Path)
    parser.add_argument("--compiler")
    args = parser.parse_args()
    args.output = args.output.resolve()
    if args.output.exists():
        raise FileExistsError(f"refusing to replace existing receipt {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        receipt = capture(args)
    except Exception as error:
        receipt = json.loads(args.output.read_text()) if args.output.exists() else {"schema_version": 1}
        receipt.update(status="failed", error_type=type(error).__name__, error=str(error))
        args.output.write_text(json.dumps(receipt, indent=2) + "\n")
        print_receipt(receipt)
        raise
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    print_receipt(receipt)


if __name__ == "__main__":
    main()
