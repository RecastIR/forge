"""Small native 2x2 calibration: CLI profiling and external sampling on/off.

This is an opt-in compilation experiment, not a runtime or performance gate.
No RSS measurement is inferred for cells without an external sampler.
"""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import statistics
import subprocess
import sys
import time

from measure import measure, process_rows
from contracts import BUILD1A_SOURCE_CONTRACT, resolve_observation_contract
from run import BASELINE, ROOT, capture, digest, records, write_json
from validate_lifetimes import BUILD1A, LIFETIME_SCHEMA, profile_contract, validate_lifetimes
from workloads import pe_inventory


CONFIGURATIONS = ((False, False), (True, False), (True, True), (False, True))
REQUIRED_STAGES = {"compilation", "input_parsing", "function_discovery", "recovery",
                   "group_analysis", "ir_construction", "ir_verification", "ir_serialization",
                   "optimization", "code_generation", "native_linking", "native_publication"}


def configuration(profile, sampling):
    return f'profile-{"on" if profile else "off"}_sampling-{"on" if sampling else "off"}'


def order(repetition):
    """Balance positions and preceding cells over four repetitions; three is partial."""
    indices = ((0, 1, 3, 2), (1, 2, 0, 3), (2, 3, 1, 0), (3, 0, 2, 1))
    return [CONFIGURATIONS[index] for index in indices[repetition % 4]]


def unsampled(argv, directory, timeout):
    directory.mkdir(parents=True, exist_ok=False)
    temporary = directory / "work" / "tmp"
    temporary.mkdir(parents=True)
    errors, stop_reason = [], None
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started_epoch = time.time_ns()
    started = time.monotonic()
    with (directory / "stdout.txt").open("wb") as out, (directory / "stderr.txt").open("wb") as err:
        process = subprocess.Popen(argv, stdout=out, stderr=err, start_new_session=True,
                                   env={**os.environ, "TMPDIR": str(temporary)})
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            stop_reason = "timeout"
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            raise
        completed = time.monotonic()
        completed_epoch = time.time_ns()
        # No other child was launched in this interval. Capture CPU before the
        # cleanup ps process, which is deliberately outside the measured interval.
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        try:
            remaining = [row for row in process_rows() if row["pgid"] == process.pid
                         and not row["state"].startswith(("Z", "X"))]
            if remaining:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                errors.append("descendants survived the compiler root")
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            errors.append(str(error))
    return {"argv": argv, "pid": process.pid, "started_unix_ns": started_epoch,
            "completion_detected_unix_ns": completed_epoch,
            "wall_seconds": completed - started,
            "cleanup_wall_seconds": time.monotonic() - completed,
            "returncode": process.returncode, "stop_reason": stop_reason,
            "cleanup_errors": errors,
            "cpu": {"user_seconds": after.ru_utime - before.ru_utime,
                    "system_seconds": after.ru_stime - before.ru_stime,
                    "scope": "RUSAGE_CHILDREN delta for the sole compiler child, including waited descendants on Darwin; excludes the calibrator and cleanup ps"},
            "stdout": "stdout.txt", "stderr": "stderr.txt"}


def qualify(receipt, text, profile_enabled, output, *, contract=None):
    diagnostics = []
    for line in text.splitlines():
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and value.get("schema_version") == 1 and "category" in value:
            diagnostics.append({key: value.get(key) for key in ("stage", "category", "code", "message")})
    errors = list(receipt.get("sampling_errors", receipt.get("cleanup_errors", [])))
    try:
        found = records(text, contract)
    except ValueError as error:
        found = []
        errors.append(str(error))
    profiles = [row for row in found if row.get("schema") == "forge.compilation-profile.v1"]
    lifetimes = [row for row in found if row.get("schema") == LIFETIME_SCHEMA]
    profile = profiles[0] if len(profiles) == 1 else None
    lifetime = None
    try:
        lifetime = validate_lifetimes(lifetimes, profile, receipt, contract=contract, execution="cli",
                                      mode="native", optimization="O2", profiling=profile_enabled)
    except ValueError as error:
        errors.append(str(error))
    if len(profiles) != int(profile_enabled):
        errors.append("profile record count differs from requested profiling mode")
    success = receipt["returncode"] == 0
    if profile:
        if profile.get("pid") != receipt["pid"] or profile.get("success") is not success:
            errors.append("profile identity or success contradicts measured process")
        stages = profile.get("stages", [])
        total = [row for row in stages if row.get("stage") == "compilation"]
        if len(total) != 1:
            errors.append("missing unique total compilation interval")
        for row in stages:
            wall = row.get("wall_seconds", -1)
            if (not row.get("complete") or not isinstance(wall, (int, float))
                    or not math.isfinite(wall) or wall < 0
                    or row.get("end_unix_ns", 0) < row.get("start_unix_ns", 1)):
                errors.append("invalid or incomplete profile interval")
        if success and (not REQUIRED_STAGES.issubset({row.get("stage") for row in stages})
                        or any(row.get("failed") for row in stages)):
            errors.append("successful native profile omitted or failed a required stage")
    if success and (not output.is_file() or output.stat().st_size == 0):
        errors.append("successful process did not publish a nonempty executable")
    if success and not any(row.get("code") == "EXECUTABLE_READY" and row.get("category") == "success"
                           for row in diagnostics):
        errors.append("successful process omitted executable publication diagnostic")
    if not success and output.exists():
        errors.append("failed compilation left a published output")
    if receipt["stop_reason"]:
        status = receipt["stop_reason"]
    elif errors:
        status = "measurement-error"
    elif success:
        status = "passed"
    else:
        failures = [row for row in diagnostics if row.get("category") != "success"]
        status = failures[-1]["category"] if failures else "compiler-failure"
    result = {"status": status, "validation_errors": errors, "diagnostics": diagnostics,
              "profile": profile}
    if profile_contract(contract) == BUILD1A:
        result["lifetimes"] = lifetime["record"] if lifetime is not None else None
    return result


def summarize(rows, repetitions):
    groups = {}
    for profile, sampling in CONFIGURATIONS:
        key = configuration(profile, sampling)
        cells = [row for row in rows if row["configuration"] == key]
        passed = [row for row in cells if row["status"] == "passed"]
        group = {"requested": repetitions, "recorded": len(cells), "passed": len(passed),
                 "complete": len(passed) == repetitions and len(cells) == repetitions}
        for metric in ("wall_seconds", "compiler_cpu_seconds"):
            values = [row[metric] for row in passed]
            group[metric] = {"median": statistics.median(values), "min": min(values), "max": max(values)} if values else None
        groups[key] = group
    comparisons = {
        "profile_effect_without_sampling": ((True, False), (False, False)),
        "profile_effect_with_sampling": ((True, True), (False, True)),
        "sampling_effect_without_profile": ((False, True), (False, False)),
        "sampling_effect_with_profile": ((True, True), (True, False)),
        "combined_effect": ((True, True), (False, False)),
    }
    ratios = {}
    for name, (numerator, denominator) in comparisons.items():
        a, b = groups[configuration(*numerator)], groups[configuration(*denominator)]
        ratios[name] = {"numerator": configuration(*numerator), "denominator": configuration(*denominator)}
        for metric in ("wall_seconds", "compiler_cpu_seconds"):
            valid = a["complete"] and b["complete"] and b[metric]["median"] > 0
            ratios[name][metric + "_median_ratio"] = a[metric]["median"] / b[metric]["median"] if valid else None
    return {"configurations": groups, "ratios": ratios,
            "interpretation": "Descriptive medians and observed min/max only. Small N, cache warming, scheduler noise and completion-detection granularity can dominate small differences. Ratios below 1 do not prove negative overhead. Do not subtract these ratios from benchmark results. Compiler CPU excludes the sampler and calibrator."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--forge", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--interval", type=float, default=0.02)
    args = parser.parse_args(argv)
    if not 1 <= args.repetitions <= 20:
        parser.error("--repetitions must be between 1 and 20")
    if any(not math.isfinite(value) or value <= 0 for value in (args.timeout, args.interval)):
        parser.error("--timeout and --interval must be finite and positive")
    args.forge, args.input, args.out = (path.resolve() for path in (args.forge, args.input, args.out))
    if args.out.exists():
        parser.error("--out must be fresh so stale artifacts cannot qualify")
    args.out.mkdir(parents=True)
    report = {"schema": "forge.compilation-calibration.v1", "status": "initializing",
              "started_utc": datetime.now(timezone.utc).isoformat(),
              "baseline_revision": BASELINE, "host": {"system": platform.system(), "machine": platform.machine(),
                                                       "platform": platform.platform(), "python": sys.version},
              "repetitions": args.repetitions, "timeout_seconds": args.timeout,
              "sample_interval_seconds": args.interval, "rows": [],
              "method": "Actual forge lift --executable CLI, fixed native optimization enabled, one PE snapshot, fresh output per cell; profiling flag and external sampling are the two factors. No translated executable is run. Unsampled cells do not infer process-group RSS; enabled profile records retain their measured parent-process metrics. Timers end when child completion is detected, before descendant cleanup. Sampling includes periodic process and work-directory scans; unsampled Popen.wait(timeout) has its own completion polling granularity."}
    destination = args.out / "calibration.json"
    write_json(destination, report)
    try:
        if platform.system() != "Darwin" or platform.machine().lower() not in {"arm64", "aarch64"}:
            raise ValueError("native calibration requires macOS ARM64; Linux is not native Darwin qualification")
        if not args.forge.is_file() or not os.access(args.forge, os.X_OK):
            raise ValueError("--forge must name the built executable CLI")
        source_input = pe_inventory(args.input)
        snapshot = args.out / "input.exe"
        shutil.copyfile(args.input, snapshot)
        if digest(snapshot) != source_input["sha256"]:
            raise ValueError("input changed while its calibration snapshot was copied")
        report["input"] = {"source_path": str(args.input), "snapshot": snapshot.name, **source_input}
        report["compiler"] = {"path": str(args.forge), "sha256": digest(args.forge)}
        report["source"] = {"revision": capture(["git", "-C", ROOT, "rev-parse", "HEAD"]),
                            "status": capture(["git", "-C", ROOT, "status", "--porcelain=v1"]),
                            "helpers": {name: digest(Path(__file__).with_name(name))
                                        for name in ("calibrate.py", "measure.py", "run.py", "workloads.py")}}
        report["source"]["source_sha256"] = {name: digest(ROOT / name) for name in BUILD1A_SOURCE_CONTRACT}
        if (report["source"]["revision"]["returncode"] or report["source"]["status"]["returncode"]
                or report["source"]["status"]["stdout"]):
            raise ValueError("calibration requires a clean committed checkout")
        contract = resolve_observation_contract(report["source"]["revision"]["stdout"].strip(),
                                                source_sha256=report["source"]["source_sha256"])
        report["status"] = "running"
        write_json(destination, report)
        for repetition in range(args.repetitions):
            for position, (profile, sampling) in enumerate(order(repetition)):
                name = configuration(profile, sampling)
                directory = args.out / f"repeat-{repetition + 1:02d}_{name}"
                output = directory / "work" / "program"
                command = [str(args.forge), "lift", str(snapshot), "--executable", "--output", str(output),
                           "--diagnostics-format", "json"]
                if profile:
                    command.append("--profile")
                row = {"repetition": repetition + 1, "position": position + 1, "configuration": name,
                       "profile_enabled": profile, "sampling_enabled": sampling, "argv": command,
                       "directory": directory.name}
                try:
                    receipt = (measure(command, directory, timeout=args.timeout, interval=args.interval)
                               if sampling else unsampled(command, directory, args.timeout))
                    write_json(directory / "measurement.json", receipt)
                    text = (directory / "stderr.txt").read_text(errors="replace")
                    result = qualify(receipt, text, profile, output, contract=contract)
                    row["lifetimes"] = result.get("lifetimes")
                    if digest(snapshot) != source_input["sha256"]:
                        result["validation_errors"].append("input snapshot changed during calibration")
                        result["status"] = "measurement-error"
                    if result["profile"]:
                        write_json(directory / "profile.json", result["profile"])
                        row["profile"] = "profile.json"
                        row["counts"] = result["profile"].get("counts", {})
                    cpu = receipt["wait4"] if sampling else receipt["cpu"]
                    row.update({"status": result["status"], "returncode": receipt["returncode"],
                                "wall_seconds": receipt["wall_seconds"],
                                "compiler_cpu_seconds": cpu["user_seconds"] + cpu["system_seconds"],
                                "cpu_accounting": "wait4" if sampling else "RUSAGE_CHILDREN delta",
                                "diagnostics": result["diagnostics"], "validation_errors": result["validation_errors"],
                                "measurement": "measurement.json"})
                    if output.is_file():
                        row["output"] = {"bytes": output.stat().st_size, "sha256": digest(output)}
                except (OSError, ValueError, subprocess.SubprocessError) as error:
                    row.update({"status": "harness-error", "error": str(error)})
                report["rows"].append(row)
                write_json(destination, report)
        report["summary"] = summarize(report["rows"], args.repetitions)
        report["status"] = "passed" if all(row["status"] == "passed" for row in report["rows"]) else "incomplete"
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        report.update({"status": "unsupported-or-setup-error", "error": str(error)})
    report["completed_utc"] = datetime.now(timezone.utc).isoformat()
    write_json(destination, report)
    print(json.dumps({"status": report["status"], "report": str(destination)}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
