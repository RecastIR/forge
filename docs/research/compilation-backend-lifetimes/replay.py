"""Independently check BUILD.1a paired receipts and report observed differences.

Reuses the historical observer/profile validators without changing their stream
or source contracts. The separate lifetime record has its own explicit checks.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests/benchmarks/compilation"))
import validate_observations as observation
from workloads import pe_inventory


WORKLOADS = ("large-body-1000", "wide-3000", "dense-1000", "deep-3000", "large-body-10000")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(), object_pairs_hook=observation.unique_object)


def require(condition, message):
    observation.require(condition, message)


def records(text):
    result = []
    allowed = {observation.PROFILE_SCHEMA, observation.DIAGNOSTIC_SCHEMA,
               "forge.compilation-lifetimes.v1"}
    for line in text.splitlines():
        try:
            value = json.loads(line, object_pairs_hook=observation.unique_object)
        except json.JSONDecodeError:
            require("forge.compilation-" not in line, "malformed raw compiler record")
            continue
        if isinstance(value, dict) and str(value.get("schema", "")).startswith("forge.compilation-"):
            require(value["schema"] in allowed, "unknown raw compiler schema")
            result.append(value)
    return result


def validate_releases(stream, profile, row):
    values = [value for value in stream if value["schema"] == "forge.compilation-lifetimes.v1"]
    if row["role"] == "baseline":
        require(not values, "baseline unexpectedly emits candidate lifetime events")
        return []
    require(len(values) == 1, "candidate has no unique lifetime record")
    value = values[0]
    require(set(value) == {"schema", "pid", "success", "releases"}
            and value["pid"] == profile["pid"] and value["success"] is profile["success"],
            "lifetime record differs from compiler invocation")
    releases = value["releases"]
    require([item.get("owner") for item in releases]
            == ["analyzed_image", "llvm_module", "llvm_context"], "missing or reordered release observations")
    stages = {stage["stage"]: stage for stage in profile["stages"]}
    begin = stages["ir_verification"]["end_unix_ns"]
    backend = stages["optimization" if row["optimization"] == "O2" else "code_generation"]["start_unix_ns"]
    for event in releases:
        require(set(event) == {"owner", "released_unix_ns", "parent_rss_bytes",
                               "parent_lifetime_peak_rss_bytes"}, "invalid release observation fields")
        timestamp = event["released_unix_ns"]
        require(type(timestamp) is int and begin <= timestamp <= backend,
                "release observation outside frontend/backend boundary")
        begin = timestamp
        for field in ("parent_rss_bytes", "parent_lifetime_peak_rss_bytes"):
            require(event[field] is None or observation.integer(event[field]), "invalid release RSS reading")
    require(releases[0]["released_unix_ns"] <= stages["ir_serialization"]["start_unix_ns"],
            "analysis retained into serialization")
    require(stages["ir_serialization"]["end_unix_ns"] <= releases[1]["released_unix_ns"],
            "module release precedes completed serialization")
    return releases


def validate_build(source):
    driver = Path(source["driver"])
    require(driver == driver.parent.parent / "tests/compilation_scalability_driver",
            "recorded driver is not the rebuilt target path")
    text = source["cmake_cache"]
    require(hashlib.sha256(text.encode()).hexdigest() == source["cmake_cache_sha256"],
            "retained CMake cache identity mismatch")
    fields = {key: re.search(r"^" + key + r":[^=\n]+=(.*)$", text, re.MULTILINE)
              for key in ("CMAKE_C_COMPILER", "CMAKE_CXX_COMPILER", "CMAKE_CXX_FLAGS",
                          "CMAKE_CXX_FLAGS_RELEASE", "FORGE_ENABLE_SANITIZERS", "LLVM_DIR",
                          "CMAKE_HOME_DIRECTORY", "CMAKE_COMMAND", "CMAKE_BUILD_TYPE")}
    require(all(fields.values()), "incomplete recorded CMake configuration")
    config = {key: value.group(1) for key, value in fields.items()}
    require(config.pop("CMAKE_HOME_DIRECTORY") == source["root"], "CMake source root mismatch")
    require(config == source["compiler_configuration"] and config["CMAKE_BUILD_TYPE"] == "Release"
            and config["FORGE_ENABLE_SANITIZERS"] == "OFF", "recorded build configuration mismatch")
    build = source["clean_build"]
    require(build["returncode"] == 0 and build["argv"] == [config["CMAKE_COMMAND"], "--build",
            str(driver.parent.parent), "--target", "compilation_scalability_driver",
            "forge_startup", "--clean-first", "--parallel", "2"], "missing matching successful clean build")


def verify_sources(manifest, history):
    for role, source in manifest["sources"].items():
        validate_build(source)
        for name, expected in source["source_sha256"].items():
            result = subprocess.run(["git", "-C", str(history), "show", source["revision"] + ":" + name],
                                    capture_output=True, check=False)
            require(result.returncode == 0 and hashlib.sha256(result.stdout).hexdigest() == expected,
                    role + " source does not match its recorded revision: " + name)
        diagnostics = source["diagnostic_contract"].encode()
        require(hashlib.sha256(diagnostics).hexdigest()
                == source["source_sha256"]["compiler/src/diagnostics.def"], "diagnostic source mismatch")
    for name, expected in manifest["producer_sha256"].items():
        result = subprocess.run(["git", "-C", str(history), "show",
                                 manifest["sources"]["candidate"]["revision"] + ":" + name],
                                capture_output=True, check=False)
        require(result.returncode == 0 and hashlib.sha256(result.stdout).hexdigest() == expected,
                "capture producer does not match its recorded revision: " + name)
    require(manifest["sources"]["baseline"]["compiler_configuration"]
            == manifest["sources"]["candidate"]["compiler_configuration"], "mixed compiler configurations")


def expected_cells(repetitions):
    expected = {}
    for role in ("baseline", "candidate"):
        for workload in WORKLOADS:
            family, target = workload.rsplit("-", 1)
            for optimization in ("O0", "O2"):
                for repetition in range(1, repetitions + 1):
                    name = f"{role}-{workload}-{optimization}-r{repetition}"
                    expected[name] = {"id": name, "role": role, "workload": workload,
                                      "family": family, "target": int(target),
                                      "optimization": optimization, "repetition": repetition}
    return expected


def validate_selection(row, expected):
    require(all(row.get(key) == value and type(row.get(key)) is type(value)
                for key, value in expected.items()), "cell identity differs from planned selection")


def validate_command(row, manifest):
    root = Path(manifest["capture_root"])
    require(root.is_absolute(), "capture root is not absolute")
    llvm = Path(manifest["llvm_bin"])
    selected = {tool["path"] for tool in manifest["tools"]}
    require(str(llvm / "opt") in selected and str(llvm / "llc") in selected,
            "command tools absent from tool identity inventory")
    archives = manifest["archive_paths"]
    require(set(archives.values()) == set(manifest["unused_object_mode_archives"]),
            "archive command inputs differ from identity inventory")
    expected = [manifest["sources"][row["role"]]["driver"],
                str(root / "inputs" / row["workload"] / "input.exe"),
                str(root / "runs" / row["id"] / "work/program"), str(llvm / "opt"), str(llvm / "llc"),
                archives["startup"], archives["runtime"], row["optimization"], "object"]
    require(row["receipt"]["argv"] == expected, "process command differs from selected comparison cell")


def statistics_of(values):
    available = [value for value in values if value is not None]
    return {"median": statistics.median(available) if available else None,
            "min": min(available) if available else None, "max": max(available) if available else None,
            "available": len(available), "requested": len(values)}


def replay(directory, history):
    root = Path(directory).resolve()
    manifest, plan = read(root / "manifest.json"), read(root / "plan.json")
    completion, results = read(root / "completion.json"), read(root / "results.json")
    require(manifest["schema"] == "forge.backend-lifetimes-capture.v1"
            and plan["schema"] == "forge.backend-lifetimes-plan.v1", "invalid capture schema")
    require(manifest["identity_rechecked_after_capture"] is True, "missing post-capture identity checks")
    require(manifest["native_guest_qualification"] is False and manifest["mode"] == "object",
            "object experiment claims native guest qualification")
    config = plan["configuration"]
    require(config == manifest["configuration"] and config["mode"] == "object"
            and config["build_configuration"] == "Release" and config["repetitions"] in (1, 2, 3),
            "invalid comparison configuration")
    require(type(config["repetitions"]) is int, "repetition count must be an integer")
    expected = expected_cells(config["repetitions"])
    require(len(plan["cells"]) == len(expected) == len(results)
            and {cell["id"] for cell in plan["cells"]} == set(expected)
            and {cell["id"] for cell in results} == set(expected), "missing or duplicate comparison cell")
    for cell in plan["cells"]:
        validate_selection(cell, expected[cell["id"]])
    require(completion["status"] == "passed" and completion["observed_cells"] == len(expected)
            and completion["expected_cells"] == len(expected) and not completion["failed_cells"],
            "capture did not finish all planned cells")
    verify_sources(manifest, history)
    validated = {}
    for row in results:
        validate_selection(row, expected[row["id"]])
        validate_command(row, manifest)
        run = root / "runs" / row["id"]
        require(row == read(run / "receipt.json"), "aggregate differs from raw per-run receipt")
        require(not records((run / "stdout.txt").read_text()), "compiler records on stdout")
        stream = records((run / "stderr.txt").read_text())
        profiles = [value for value in stream if value["schema"] == observation.PROFILE_SCHEMA]
        diagnostics = [value for value in stream if value["schema"] == observation.DIAGNOSTIC_SCHEMA]
        require(len(profiles) == 1 and stream[-1] is profiles[0], "missing final compiler profile")
        profile = profiles[0]
        receipt = row["receipt"]
        observation.validate_samples(receipt, config)
        observation.validate_cleanup(receipt, True, [])
        observation.validate_profile(profile, receipt, row)
        observation.validate_diagnostics(diagnostics, {"diagnostics": observation.parse_diagnostic_contract(
            manifest["sources"][row["role"]]["diagnostic_contract"])})
        observation.validate_outcome(row, profile, diagnostics, config, root)
        require(row["profile"] == observation.normalize(profile, receipt), "profile attribution differs from raw stream")
        fixture = root / "inputs" / row["workload"]
        workload = read(fixture / "workload.json")
        require(pe_inventory(fixture / "input.exe") == workload["pe"]
                and row["input_sha256"] == workload["pe"]["sha256"], "changed workload input")
        for actual, predicted in (("recovered_functions", "expected_reachable_functions"),
                                  ("recovered_instructions", "expected_reachable_instructions"),
                                  ("call_graph_edges", "expected_call_edges")):
            require(profile["counts"][actual] == workload[predicted], "recovered graph differs from input declaration")
        output = root / "objects" / (row["output_sha256"] + ".o")
        require(row["retained_output"] == str(output.relative_to(root))
                and output.stat().st_size == row["output_bytes"] and digest(output) == row["output_sha256"],
                "retained native object identity mismatch")
        releases = validate_releases(stream, profile, row)
        stages = {stage["stage"]: stage for stage in profile["stages"]}
        backend = stages["optimization" if row["optimization"] == "O2" else "code_generation"]
        metrics = {"wall_seconds": receipt["wall_seconds"],
                   "parent_backend_start_rss_bytes": backend["parent_rss_start_bytes"],
                   "parent_lifetime_high_water_rss_bytes": max(
                       (stage["parent_lifetime_peak_rss_end_bytes"] for stage in profile["stages"]
                        if stage["parent_lifetime_peak_rss_end_bytes"] is not None), default=None),
                   "sampled_group_peak_rss_bytes": receipt["sampled_process_group_peak_rss_bytes"],
                   "temporary_logical_peak_bytes": receipt["sampled_work_directory_peak_logical_bytes"],
                   "temporary_allocated_peak_bytes": receipt["sampled_work_directory_peak_allocated_bytes"],
                   "sampler_wall_seconds": receipt["sampler_wall_seconds"],
                   "object_bytes": row["output_bytes"]}
        validated[row["id"]] = {"metrics": metrics, "releases": releases,
                                 "stages": profile["stages"], "counts": profile["counts"],
                                 "output_sha256": row["output_sha256"]}
    comparisons = []
    for workload in WORKLOADS:
        for optimization in ("O0", "O2"):
            entries = {role: [validated[f"{role}-{workload}-{optimization}-r{repetition}"]
                              for repetition in range(1, config["repetitions"] + 1)]
                       for role in ("baseline", "candidate")}
            for baseline, candidate in zip(entries["baseline"], entries["candidate"]):
                require(baseline["output_sha256"] == candidate["output_sha256"]
                        and baseline["counts"] == candidate["counts"], "paired generated object or counts differ")
            values = {role: {key: statistics_of([item["metrics"][key] for item in items])
                            for key in items[0]["metrics"]} for role, items in entries.items()}
            differences = {key: statistics_of([candidate["metrics"][key] - baseline["metrics"][key]
                                                if candidate["metrics"][key] is not None and baseline["metrics"][key] is not None else None
                                                for baseline, candidate in zip(entries["baseline"], entries["candidate"])])
                           for key in entries["baseline"][0]["metrics"]}
            comparisons.append({"workload": workload, "optimization": optimization,
                                "roles": values, "paired_candidate_minus_baseline": differences,
                                "identical_objects_and_counts": True})
    return {"schema": "forge.backend-lifetimes-comparison.v1", "status": "passed",
            "native_guest_qualification": False, "validated_cells": len(validated),
            "replay_sha256": digest(Path(__file__)),
            "observation_validator_sha256": digest(ROOT / "tests/benchmarks/compilation/validate_observations.py"),
            "source_revisions": {role: source["revision"] for role, source in manifest["sources"].items()},
            "comparisons": comparisons,
            "limitations": list(observation.LIMITATIONS) + [
                "Linux x86_64 compiler processes generated ARM64 Mach-O objects; no translated guest was executed.",
                "Release events report completed destructors; they are not allocator-reclamation or unique-residency measurements.",
                "Per-role compiler binaries and host tool binaries are hashed but are not retained in this capture.",
                f"{config['repetitions']} repeated pairs do not establish a precise small timing effect. No profile-off overhead estimate is subtracted."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = replay(args.capture, args.history)
    except (KeyError, OSError, TypeError, ValueError) as error:
        result = {"schema": "forge.backend-lifetimes-comparison.v1", "status": "failed",
                  "native_guest_qualification": False, "error": str(error)}
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
