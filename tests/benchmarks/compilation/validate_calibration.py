"""Independently reconcile retained BUILD native calibration observations.

The CLI's profile and diagnostic records, per-cell process receipt, recorded
2x2 configuration and derived medians/ratios must agree. No compiler runs here.
"""

import hashlib
import json
import math
from pathlib import Path
import re
import statistics

from validate_observations import (PROFILE_SCHEMA, compiler_records, integer, number, require,
                                   unique_object, validate_cleanup, validate_profile, validate_samples)
from validate_lifetimes import BUILD1A, LIFETIME_SCHEMA, profile_contract, validate_lifetimes


CONFIGURATIONS = ("profile-off_sampling-off", "profile-on_sampling-off",
                  "profile-on_sampling-on", "profile-off_sampling-on")
POSITIONS = ((0, 1, 3, 2), (1, 2, 0, 3), (2, 3, 1, 0), (3, 0, 2, 1))
COMPARISONS = {
    "profile_effect_without_sampling": (1, 0), "profile_effect_with_sampling": (2, 3),
    "sampling_effect_without_profile": (3, 0), "sampling_effect_with_profile": (2, 1),
    "combined_effect": (2, 0),
}
LIMITATIONS = [
    "Calibration input/compiler/product hashes identify producer observations. Omitted binary bytes cannot be "
    "rehashed or checked as native executables by this offline verifier, and no translated executable is run.",
    "Unsampled cells retain RUSAGE_CHILDREN CPU deltas and cleanup error observations, but no process-group "
    "RSS scans, parent wait4 maximum or cleanup state/signal trace. None are inferred from profiled/sampled cells.",
    "Calibration ratios are descriptive observed median ratios; observer/polling overhead, scheduler noise, "
    "cache warming and small sample size remain. No overhead is subtracted from performance measurements.",
]


def local(root, relative):
    require(isinstance(relative, str) and relative and not Path(relative).is_absolute(), "invalid calibration path")
    path = (root / relative).resolve()
    require(path.is_relative_to(root.resolve()), "calibration path escapes retained evidence")
    return path


def read_json(path):
    return json.loads(path.read_text(), object_pairs_hook=unique_object)


def digest_identity(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def same_number(actual, expected, message):
    require(number(actual) and math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-10), message)


def cli_records(path, contract=None):
    text = path.read_text(errors="replace")
    found = compiler_records(text, contract)
    require(all(row["schema"] in {PROFILE_SCHEMA, LIFETIME_SCHEMA} for row in found),
            "driver diagnostic in CLI calibration stream")
    profiles = [row for row in found if row["schema"] == PROFILE_SCHEMA]
    lifetimes = [row for row in found if row["schema"] == LIFETIME_SCHEMA]
    diagnostics = []
    for line in text.splitlines():
        try:
            row = json.loads(line, object_pairs_hook=unique_object)
        except json.JSONDecodeError:
            require("schema_version" not in line, "malformed CLI calibration diagnostic")
            continue
        if isinstance(row, dict) and "schema_version" in row:
            require(row["schema_version"] == 1 and all(key in row for key in ("stage", "category", "code", "message", "context")),
                    "unknown CLI calibration diagnostic schema")
            diagnostics.append(row)
    return profiles, diagnostics, lifetimes


def validate_report_identity(report, manifest, source, calibration_contract):
    require(report.get("schema") == "forge.compilation-calibration.v1", "unknown calibration schema")
    require(report.get("baseline_revision") == manifest["audited_baseline"], "calibration baseline differs from experiment")
    provenance = report.get("source", {})
    revision, status = provenance.get("revision", {}), provenance.get("status", {})
    require(revision.get("returncode") == 0 and revision.get("stdout", "").strip() == manifest["measurement_revision"],
            "calibration measurement revision differs from experiment")
    require(status.get("returncode") == 0 and status.get("stdout") == "", "calibration checkout was not clean")
    helpers = provenance.get("helpers", {})
    require(set(helpers) == {"calibrate.py", "measure.py", "run.py", "workloads.py"}
            and all(value == manifest["producer_sha256"].get(name) for name, value in helpers.items()),
            "calibration producer identities differ from measurement contract")
    require(report.get("host", {}).get("system") == "Darwin"
            and report["host"].get("machine", "").lower() in {"arm64", "aarch64"}
            and manifest.get("native_darwin_arm64") is True, "calibration native environment is not qualified")
    require(isinstance(report.get("compiler", {}).get("path"), str) and digest_identity(report["compiler"].get("sha256")),
            "calibration compiler identity is missing")
    input_record = report.get("input", {})
    require(input_record.get("snapshot") == "input.exe" and digest_identity(input_record.get("sha256")),
            "invalid calibration input snapshot identity")
    require(all(input_record.get(key) == value for key, value in source["pe"].items()),
            "calibration input inventory differs from its generated workload")
    parameters = source.get("parameters", {})
    require(parameters.get("family") == "large-body" and integer(parameters.get("target"), positive=True),
            "calibration input is not the selected large-body workload")
    expected_input = str(Path(manifest["configuration"]["out"]) / "inputs"
                         / f'large-body-{parameters["target"]}' / "input.exe")
    require(input_record.get("source_path") == expected_input,
            "calibration input source path differs from the configured experiment")
    require(integer(report.get("repetitions"), positive=True) and report["repetitions"] <= 20,
            "invalid recorded calibration repetition count")
    for key in ("timeout_seconds", "sample_interval_seconds"):
        require(number(report.get(key)) and report[key] > 0, "invalid calibration resource limit: " + key)
    for key in ("repetitions", "timeout_seconds", "sample_interval_seconds"):
        require(report[key] == calibration_contract[key],
                "calibration configuration contradicts applicable native workflow: " + key)


def validate_unsampled(receipt):
    require(integer(receipt.get("pid"), positive=True) and type(receipt.get("returncode")) is int,
            "invalid unsampled process identity/exit")
    start, end = receipt.get("started_unix_ns"), receipt.get("completion_detected_unix_ns")
    require(integer(start, positive=True) and integer(end, positive=True) and start <= end,
            "invalid unsampled compilation interval")
    require(number(receipt.get("wall_seconds")) and receipt["wall_seconds"] > 0
            and number(receipt.get("cleanup_wall_seconds")), "invalid unsampled duration")
    require(receipt.get("cleanup_errors") == [], "unsampled cleanup failed")
    require(not any(key in receipt for key in ("samples", "processes", "wait4", "sampled_process_group_peak_rss_bytes")),
            "unsampled cell claims process-group resource measurements")
    cpu = receipt.get("cpu", {})
    require(number(cpu.get("user_seconds")) and number(cpu.get("system_seconds")), "invalid unsampled CPU observation")


def validate_cell(root, name, report, row, source, contract, limitations, original_hashes):
    profile_on, sampling_on = row["profile_enabled"], row["sampling_enabled"]
    require(type(profile_on) is bool and type(sampling_on) is bool, "invalid calibration factor values")
    expected_configuration = f'profile-{"on" if profile_on else "off"}_sampling-{"on" if sampling_on else "off"}'
    require(row.get("configuration") == expected_configuration, "calibration factor configuration contradicts its label")
    cell = f'repeat-{row["repetition"]:02d}_{expected_configuration}'
    require(row.get("directory") == cell and row.get("measurement") == "measurement.json", "incorrect calibration receipt identity")
    directory = local(root, name + "/" + cell)
    receipt = read_json(directory / "measurement.json")
    require(receipt.get("stdout") == "stdout.txt" and receipt.get("stderr") == "stderr.txt", "invalid calibration log identity")
    snapshot = report["input"]["source_path"].rsplit("/inputs/", 1)[0] + "/" + name + "/input.exe"
    output = snapshot.rsplit("/", 1)[0] + "/" + cell + "/work/program"
    command = [report["compiler"]["path"], "lift", snapshot, "--executable", "--output", output,
               "--diagnostics-format", "json"] + (["--profile"] if profile_on else [])
    require(row.get("argv") == command and receipt.get("argv") == command, "calibration command contradicts its recorded factors/input/output")
    require(row.get("returncode") == receipt["returncode"], "calibration outcome differs from process exit")
    same_number(row.get("wall_seconds"), receipt["wall_seconds"], "calibration wall duration differs from process receipt")
    require(row.get("validation_errors") == [], "calibration producer qualification failed")
    if sampling_on:
        validate_samples(receipt, {"interval": report["sample_interval_seconds"]})
        require(receipt["sampling_errors"] == [], "calibration resource sampling failed")
        validate_cleanup(receipt, contract["cleanup_required"], limitations)
    else:
        validate_unsampled(receipt)
    cpu = receipt["wait4"] if sampling_on else receipt["cpu"]
    require(row.get("cpu_accounting") == ("wait4" if sampling_on else "RUSAGE_CHILDREN delta"),
            "calibration CPU accounting scope differs from configuration")
    cpu_seconds = cpu["user_seconds"] + cpu["system_seconds"]
    same_number(row.get("compiler_cpu_seconds"), cpu_seconds, "calibration CPU sum differs from process receipt")
    stdout_profiles, stdout_diagnostics, stdout_lifetimes = cli_records(directory / "stdout.txt", contract)
    require(not stdout_profiles and not stdout_diagnostics and not stdout_lifetimes,
            "calibration compiler observations appeared on stdout")
    profiles, diagnostics, lifetimes = cli_records(directory / "stderr.txt", contract)
    require(len(profiles) <= int(profile_on), "raw profile count contradicts calibration profiling mode")
    lifetime = validate_lifetimes(lifetimes, profiles[0] if profiles else None, receipt, contract=contract,
                                  execution="cli", mode="native", optimization="O2", profiling=profile_on)
    limitations.extend(lifetime["limitations"])
    if profile_contract(contract) == BUILD1A:
        require(row.get("lifetimes") == lifetime["record"],
                "derived calibration lifetime record disagrees with raw compiler stream")
    require(row.get("diagnostics") == [{key: diagnostic[key] for key in ("stage", "category", "code", "message")}
                                      for diagnostic in diagnostics], "calibration diagnostics differ from raw compiler observations")
    for diagnostic in diagnostics:
        require(isinstance(diagnostic["message"], str) and diagnostic["message"], "empty calibration diagnostic")
        if diagnostic["code"] == "EXECUTABLE_READY":
            require(diagnostic["category"] == "success" and diagnostic["stage"] == "publication",
                    "calibration publication diagnostic classification differs")
            require(diagnostic["context"].get("input") == snapshot and diagnostic["context"].get("output") == output,
                    "calibration publication diagnostic belongs to another input/output")
        else:
            expected = contract["diagnostics"].get(diagnostic["code"])
            require(expected and all(diagnostic[key] == expected[key] for key in ("stage", "category")),
                    "calibration failure classification contradicts diagnostic code")
    code, stop = receipt["returncode"], receipt.get("stop_reason")
    if stop:
        require(stop == "timeout" and row.get("status") == "timeout" and receipt["wall_seconds"] > report["timeout_seconds"],
                "calibration resource stop lacks timeout enforcement observation")
        require(profiles or code == -9, "profile-free calibration timeout lacks SIGKILL process exit")
    elif code == 0:
        require(row.get("status") == "passed" and len(diagnostics) == 1 and diagnostics[0]["code"] == "EXECUTABLE_READY",
                "calibration success lacks successful publication and process exit")
        require(len(profiles) == int(profile_on), "successful profiled calibration lacks its raw profile")
    else:
        require(code == 1 and diagnostics and row.get("status") == diagnostics[-1]["category"]
                and diagnostics[-1]["category"] != "success", "calibration failure classification contradicts process diagnostics")
    if code != 0:
        require("output" not in row and not (directory / "work/program").exists(), "failed calibration published an output")
    else:
        artifact = row.get("output", {})
        require(integer(artifact.get("bytes"), positive=True) and digest_identity(artifact.get("sha256")),
                "successful calibration lacks its artifact identity")
        if original_hashes is not None:
            require(original_hashes.get(name + "/" + cell + "/work/program") == artifact["sha256"],
                    "calibration published identity contradicts original artifact hash inventory")
        if (directory / "work/program").exists():
            data = (directory / "work/program").read_bytes()
            require(len(data) == artifact["bytes"] and hashlib.sha256(data).hexdigest() == artifact["sha256"],
                    "retained calibration product differs from published identity")
    if profiles:
        profile = profiles[0]
        require(row.get("profile") == "profile.json" and read_json(directory / "profile.json") == profile
                and row.get("counts") == profile["counts"], "calibration profile/counters differ from raw compiler stream")
        profile_row = {"mode": "native", "optimization": "O2", "status": row["status"],
                       "output_bytes": row.get("output", {}).get("bytes"), "output_sha256": row.get("output", {}).get("sha256")}
        validate_profile(profile, receipt, profile_row, allow_unsampled=not sampling_on)
        if code == 0:
            for field, source_field in (("recovered_instructions", "expected_reachable_instructions"),
                                        ("recovered_functions", "expected_reachable_functions"),
                                        ("call_graph_edges", "expected_call_edges")):
                require(profile["counts"][field] == source[source_field],
                        "calibration recovered counts differ from the retained input graph: " + field)
    else:
        require("profile" not in row and "counts" not in row and not (directory / "profile.json").exists(),
                "unprofiled calibration retains unexplained profile evidence")
    return {"configuration": expected_configuration, "status": row["status"],
            "wall_seconds": receipt["wall_seconds"], "compiler_cpu_seconds": cpu_seconds}


def recompute_summary(rows, repetitions):
    groups = {}
    for label in CONFIGURATIONS:
        cells = [row for row in rows if row["configuration"] == label]
        successes = [row for row in cells if row["status"] == "passed"]
        group = {"requested": repetitions, "recorded": len(cells), "passed": len(successes),
                 "complete": len(cells) == len(successes) == repetitions}
        for metric in ("wall_seconds", "compiler_cpu_seconds"):
            values = sorted(row[metric] for row in successes)
            group[metric] = {"min": values[0], "max": values[-1], "median": statistics.median(values)} if values else None
        groups[label] = group
    ratios = {}
    for name, (numerator_index, denominator_index) in COMPARISONS.items():
        numerator, denominator = CONFIGURATIONS[numerator_index], CONFIGURATIONS[denominator_index]
        a, b = groups[numerator], groups[denominator]
        ratios[name] = {"numerator": numerator, "denominator": denominator}
        for metric in ("wall_seconds", "compiler_cpu_seconds"):
            ratios[name][metric + "_median_ratio"] = (a[metric]["median"] / b[metric]["median"]
                if a["complete"] and b["complete"] and b[metric]["median"] > 0 else None)
    return {"configurations": groups, "ratios": ratios}


def validate_calibrations(directory, contract):
    root = Path(directory).resolve()
    errors, limitations, reports = [], list(LIMITATIONS), []
    cells = successes = 0
    calibration_contract = contract.get("calibration")
    actual = {path.parent.name for path in root.glob("calibration-*/calibration.json")}
    if not isinstance(calibration_contract, dict):
        if actual:
            errors.append({"calibration": "contract", "error": "native calibration workflow configuration is unqualified; "
                           "bind a reviewed workflow through historical verification before certifying calibration"})
        return {"passed": not errors, "errors": errors, "limitations": [], "cells": 0, "successful_cells": 0,
                "calibrations": [], "scope": "No applicable native calibration contract was established."}
    # These are reviewed workflow targets, not current calibrator defaults.
    targets = [target for target in calibration_contract["targets"]
               if (root / f"large-body-{target}-input.json").is_file()]
    expected = {f"calibration-{target}" for target in targets}
    if actual != expected:
        errors.append({"calibration": "inventory", "error": f"calibration reports differ from available workflow inputs: expected {sorted(expected)}, actual {sorted(actual)}"})
    if not actual and not expected:
        return {"passed": not errors, "errors": errors, "limitations": [], "cells": 0, "successful_cells": 0,
                "calibrations": [], "scope": "No native calibration inputs were selected."}
    manifest = read_json(root / "manifest.json")
    original_hashes = read_json(root / "sha256.json") if (root / "sha256.json").is_file() else None
    if original_hashes is not None and not isinstance(original_hashes, dict):
        return {"passed": False, "errors": [{"calibration": "identity", "error": "invalid original artifact hash inventory"}],
                "limitations": limitations, "cells": 0, "successful_cells": 0, "calibrations": []}
    compiler_identities = set()
    for name in sorted(actual):
        try:
            report = read_json(root / name / "calibration.json")
            source = read_json(root / ("large-body-" + name.removeprefix("calibration-") + "-input.json"))
            if profile_contract(contract) == BUILD1A:
                require(report.get("source", {}).get("source_sha256") == contract["source_sha256"],
                        "calibration compiler sources differ from current observation contract")
            validate_report_identity(report, manifest, source, calibration_contract)
            if original_hashes is not None:
                require(original_hashes.get(name + "/input.exe") == report["input"]["sha256"],
                        "calibration input identity contradicts original artifact hash inventory")
            compiler_identities.add(report["compiler"]["sha256"])
            repetitions = report["repetitions"]
            rows = report.get("rows")
            require(isinstance(rows, list), "missing calibration cell inventory")
            expected_cells = [(repetition, CONFIGURATIONS[index], position + 1)
                              for repetition in range(1, repetitions + 1)
                              for position, index in enumerate(POSITIONS[(repetition - 1) % 4])]
            require([(row.get("repetition"), row.get("configuration"), row.get("position")) for row in rows] == expected_cells,
                    "calibration 2x2 repetition/position inventory is incomplete, duplicated or reordered")
            observed = []
            for row in rows:
                cells += 1
                try:
                    value = validate_cell(root, name, report, row, source, contract, limitations, original_hashes)
                    observed.append(value)
                    successes += value["status"] == "passed"
                except (ValueError, KeyError, TypeError, AttributeError, IndexError, OSError) as error:
                    errors.append({"calibration": name, "cell": row.get("directory"), "error": str(error)})
            require(report.get("status") == ("passed" if all(row.get("status") == "passed" for row in rows) else "incomplete"),
                    "calibration aggregate outcome contradicts cell outcomes")
            if len(observed) == len(rows):
                expected_summary = recompute_summary(observed, repetitions)
                summary = report.get("summary", {})
                require(all(summary.get(key) == value for key, value in expected_summary.items()),
                        "calibration derived medians/ratios differ from process observations")
                reports.append({"calibration": name, "status": report["status"], "cells": len(rows),
                                "successful_cells": sum(row["status"] == "passed" for row in observed),
                                "summary": expected_summary})
        except (ValueError, KeyError, TypeError, AttributeError, IndexError, OSError) as error:
            errors.append({"calibration": name, "error": str(error)})
    if len(compiler_identities) > 1:
        errors.append({"calibration": "identity", "error": "calibration inputs used different recorded CLI compiler binaries"})
    return {"passed": not errors, "errors": errors, "limitations": sorted(set(limitations)),
            "cells": cells, "successful_cells": successes, "calibrations": reports}
