#!/usr/bin/env python3
"""Run identified Windows RTP.2a fixtures under pinned Wine; never a Windows oracle."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import subprocess

from fp_probe import summarize


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def wine_path(path):
    return "Z:" + str(Path(path).resolve()).replace("/", "\\")


def execute(command, *, timeout=45):
    try:
        process = subprocess.run([str(value) for value in command], capture_output=True,
                                 timeout=timeout, check=False)
        return {"command": [str(value) for value in command], "returncode": process.returncode,
                "timeout": False, "stdout": process.stdout, "stderr": process.stderr}
    except subprocess.TimeoutExpired as error:
        return {"command": [str(value) for value in command], "returncode": None,
                "timeout": True, "stdout": error.stdout or b"", "stderr": error.stderr or b""}


def text_log(result, stdout_file=None):
    return {key: value for key, value in result.items() if key not in {"stdout", "stderr"}} | {
        "stdout_file": stdout_file,
        "stdout": result["stdout"].decode(errors="replace") if stdout_file is None else None,
        "stderr": result["stderr"].decode(errors="replace")}


def module_identity(windows_path):
    prefix = Path(os.environ.get("WINEPREFIX", str(Path.home() / ".wine")))
    parts = windows_path.replace("\\", "/").split("/")
    if not parts or parts[0].lower() != "c:":
        return {"resolved_windows_path": windows_path, "file_sha256": None,
                "limitation": "resolved path is not in Wine C drive"}
    actual = prefix / "drive_c"
    for part in parts[1:]:
        if actual.is_dir():
            matches = [item for item in actual.iterdir() if item.name.lower() == part.lower()]
            actual = matches[0] if len(matches) == 1 else actual / part
        else:
            actual /= part
    return {"resolved_windows_path": windows_path, "host_path": str(actual),
            "file_sha256": digest(actual) if actual.is_file() else None,
            "bytes": actual.stat().st_size if actual.is_file() else None,
            "limitation": "Wine module file identity; Wine loader/native support dependencies remain part of the pinned image"}


def boundary_observation(outcome, kind, left_gap, right_gap):
    observation = {"kind": kind, "left_gap": left_gap, "right_gap": right_gap,
                   "domain": "valid-string" if kind < 5 else "invalid-input-characterization",
                   "host_returncode": outcome["returncode"], "timeout": outcome["timeout"]}
    stdout = outcome["stdout"].decode(errors="replace")
    stderr = outcome["stderr"].decode(errors="replace")
    try:
        value = json.loads(stdout)
    except (ValueError, TypeError):
        value = None
    if (outcome["returncode"] == 0 and not outcome["timeout"] and isinstance(value, dict)
            and value.get("kind") == kind and value.get("left_gap") == left_gap
            and value.get("right_gap") == right_gap and "value" in value):
        observation.update(value)
        observation["completion"] = "fixture-returned-result"
        return observation, True

    fault_lines = [line for line in (stdout + "\n" + stderr).splitlines()
                   if "Unhandled exception: page fault on read access" in line
                   or "Unhandled page fault on read access" in line]
    observation["diagnosed_read_page_fault"] = bool(fault_lines)
    observation["fault_diagnostic_lines"] = fault_lines
    observation["stdout_sha256"] = hashlib.sha256(outcome["stdout"]).hexdigest()
    observation["stderr_sha256"] = hashlib.sha256(outcome["stderr"]).hexdigest()
    observation["guest_exception_code"] = None
    observation["host_exit_status_is_guest_status"] = False
    if outcome["timeout"]:
        observation["completion"] = "timeout-after-fault-diagnostic" if fault_lines else "timeout-unclassified"
        return observation, False
    if fault_lines:
        # The pinned Wine debugger can exit zero after the guest faulted. A
        # captured diagnostic, not that wrapper status, identifies this path.
        observation["completion"] = "wine-diagnosed-read-page-fault"
        return observation, kind >= 5
    observation["completion"] = "unclassified-no-fixture-result"
    observation["diagnostic"] = (stdout + "\n" + stderr)[-4000:]
    return observation, False


def run_fp(args, output, commands):
    source = args.windows / "fp"
    windows = json.loads((source / "fp-results.json").read_text())
    corpus = source / "corpus.txt"
    if digest(corpus) != windows["input_sha256"] or "windows" not in windows:
        raise ValueError("missing or mismatched Windows FP provenance")
    output.mkdir()
    report = {key: windows[key] for key in ["source_sha", "compiler", "patterns", "upstream", "fixture_sha256", "input_sha256"]}
    report.update(stage="Wine-host-owned-harness-not-Windows-or-Forge", platform=platform.platform(),
                  machine=platform.machine(), producer_windows_receipt_sha256=digest(source / "fp-results.json"),
                  builds={})
    all_rows = {}
    failures = []
    for optimization in ["O0", "O2"]:
        binary = source / f"fp-{optimization}.exe"
        if digest(binary) != windows["builds"][optimization]["executable_sha256"]:
            raise ValueError("Windows FP executable identity mismatch")
        result = execute([args.wine, binary, wine_path(corpus)])
        vector = output / f"fp-{optimization}.jsonl"
        vector.write_bytes(result["stdout"])
        commands.append(text_log(result, str(vector)))
        build = {"executable_sha256": digest(binary), "result_vector_sha256": digest(vector),
                 "returncode": result["returncode"], "timeout": result["timeout"]}
        if result["returncode"] == 0:
            records = [json.loads(line) for line in result["stdout"].splitlines()]
            identity, rows = records[0], records[1:]
            if identity.pop("kind") != "identity" or any(row.pop("kind") != "result" for row in rows):
                raise ValueError("unexpected FP vector format")
            identity["wine_module"] = module_identity(identity["runtime_path"])
            build.update(identity=identity, summary=summarize(rows, True))
            all_rows[optimization] = rows
        else:
            build["stage"] = "Wine-reference-execution-blocked"
            failures.append(f"FP {optimization}: returncode={result['returncode']}, timeout={result['timeout']}")
        report["builds"][optimization] = build
    if len(all_rows) == 2:
        report["optimization_record_differences"] = sum(a != b for a, b in zip(all_rows["O0"], all_rows["O2"]))
    (output / "fp-results.json").write_text(json.dumps(report, indent=2) + "\n")
    return report, failures


def run_strings(args, output, commands):
    source = args.windows / "strcmp"
    windows = json.loads((source / "windows-strcmp.json").read_text())
    corpus = source / "corpus.bin"
    if digest(corpus) != windows["input_vector_sha256"]:
        raise ValueError("Windows strcmp input identity mismatch")
    output.mkdir()
    report = {"stage": "Wine-native-reference-not-Windows-or-Forge",
              "producer_windows_receipt_sha256": digest(source / "windows-strcmp.json"),
              "input_vector_sha256": windows["input_vector_sha256"], "source_head": windows["source_head"],
              "compiler": windows["compiler"], "builds": []}
    failures = []
    for prior_build in windows["builds"]:
        optimization = prior_build["optimization"].lstrip("-")
        binary = source / f"windows-strcmp-{optimization}.exe"
        if digest(binary) != prior_build["binary_sha256"]:
            raise ValueError("Windows strcmp executable identity mismatch")
        build = {"optimization": optimization, "binary_sha256": digest(binary), "variants": []}
        for variant in ["msvcrt", "musl", "normalized", "staged-negative"]:
            values = output / f"{optimization}-{variant}.bin"
            result = execute([args.wine, binary, variant, "corpus", wine_path(corpus), wine_path(values)])
            commands.append(text_log(result))
            summary = {"name": variant, "returncode": result["returncode"], "timeout": result["timeout"]}
            if result["returncode"] == 0:
                summary.update(json.loads(result["stdout"]))
                raw = values.read_bytes()
                if len(raw) != windows["cases"] * 4 or summary["cases"] != windows["cases"]:
                    raise ValueError("incomplete Wine strcmp vector")
                reference = source / f"{optimization}-msvcrt.bin"
                expected = next(item for item in prior_build["variants"] if item["name"] == "msvcrt")
                if digest(reference) != expected["result_vector_sha256"]:
                    raise ValueError("Windows strcmp result identity mismatch")
                a = struct.unpack(f"<{windows['cases']}i", raw)
                b = struct.unpack(f"<{windows['cases']}i", reference.read_bytes())
                summary.update(result_vector_sha256=digest(values), exact_windows_mismatches=sum(x != y for x, y in zip(a, b)),
                               sign_windows_mismatches=sum(((x > 0) - (x < 0)) != ((y > 0) - (y < 0)) for x, y in zip(a, b)))
            else:
                failures.append(f"strcmp {optimization}/{variant}: returncode={result['returncode']}, timeout={result['timeout']}")
            summary["boundary"] = []
            for kind, left_gap, right_gap in [(0, 0, 0), (0, 1, 63), (1, 0, 0), (2, 0, 0),
                                               (3, 0, 0), (4, 0, 0), (5, 0, 0), (6, 0, 0), (9, 0, 0)]:
                outcome = execute([args.wine, binary, variant, "boundary", kind, left_gap, right_gap], timeout=20)
                commands.append(text_log(outcome))
                observation, classified = boundary_observation(outcome, kind, left_gap, right_gap)
                if not classified:
                    failures.append(f"Wine boundary lacks a qualified outcome: {optimization}/{variant}/{kind}: {observation['completion']}")
                summary["boundary"].append(observation)
            build["variants"].append(summary)
        report["builds"].append(build)
    report["runtime_module"] = module_identity(r"C:\windows\system32\msvcrt.dll")
    (output / "wine-strcmp.json").write_text(json.dumps(report, indent=2) + "\n")
    return report, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--windows", type=Path, required=True)
    parser.add_argument("--wine", default="/usr/lib/wine/wine64")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.windows = args.windows.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    commands = []
    version = execute([args.wine, "--version"])
    commands.append(text_log(version))
    if version["returncode"] or not version["stdout"].decode().strip().startswith("wine-8.0"):
        raise ValueError("requires the repository's pinned Wine 8.0 reference")
    receipt = {"stage": "Wine-reference-separate-from-Windows", "wine_version": version["stdout"].decode().strip(),
               "host": platform.platform(), "wineprefix": os.getenv("WINEPREFIX"),
               "image_identity": os.getenv("RTP2A_WINE_IMAGE_ID"),
               "environment": {key: os.getenv(key) for key in ["WINEARCH", "WINEDEBUG", "WINEDLLOVERRIDES"]},
               "failures": []}
    try:
        receipt["fp"], fp_failures = run_fp(args, output / "fp", commands)
        receipt["strcmp"], string_failures = run_strings(args, output / "strcmp", commands)
        receipt["failures"] = fp_failures + string_failures
        receipt["complete"] = not receipt["failures"]
    finally:
        (output / "commands.json").write_text(json.dumps(commands, indent=2) + "\n")
        (output / "wine-results.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print("RTP2A_WINE_JSON=" + json.dumps(receipt, separators=(",", ":")))
    if receipt["failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
