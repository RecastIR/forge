"""Independently check BUILD.1a paired receipts and report observed differences.

Uses the ordinary producer-specific observation contracts and lifetime validator.
The pinned historical capture contract independently establishes inventories; no
raw observation or measured-source identity is rewritten.
"""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import sys


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests/benchmarks/compilation"))
import validate_observations as observation
import contracts
import validate_lifetimes
from workloads import Workload, generate, pe_inventory
import capture_contract as capture


WORKLOADS = capture.WORKLOADS
# All repository-local code used by this verifier, including transitive imports.
# This is the later validator inventory, independent of the immutable capture
# producer inventory. Standard-library/runtime identities are outside its scope.
VALIDATOR_DEPENDENCIES = (
    "docs/research/compilation-backend-lifetimes/replay.py",
    "docs/research/compilation-backend-lifetimes/capture_contract.py",
    "docs/research/evidence_revisions.py",
    "tests/benchmarks/compilation/contracts.py",
    "tests/benchmarks/compilation/validate_observations.py",
    "tests/benchmarks/compilation/validate_lifetimes.py",
    "tests/benchmarks/compilation/workloads.py",
)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(), object_pairs_hook=observation.unique_object)


def require(condition, message):
    observation.require(condition, message)


def validation_identity(extra_dependencies=()):
    """Record the executing checkout's validator bytes and their Git binding.

    Reports may be written into a dirty worktree. Only these dependency bytes
    determine whether this invocation used a committed validation implementation.
    A supplemental consumer can extend the same inventory with its own module.
    """
    dependencies = sorted(set(VALIDATOR_DEPENDENCIES) | set(extra_dependencies))
    history = capture.History(ROOT)
    revision = history.commit("HEAD")
    actual, committed = {}, {}
    for name in dependencies:
        capture.source_path(name)
        actual[name] = digest(ROOT / name)
        committed[name] = (capture.sha256(history.read(revision, name))
                           if history.object_id(revision, name) is not None else None)
    changed = [name for name in dependencies if actual[name] != committed[name]]
    return {"revision": revision, "dependency_sha256": actual,
            "committed_dependency_sha256": committed,
            "dependencies_match_revision": not changed, "uncommitted_dependencies": changed}


def records(text, contract=None):
    return observation.compiler_records(text, contract)


def validate_releases(stream, profile, row, contract, receipt):
    result = validate_lifetimes.validate_lifetimes(
        [value for value in stream if value["schema"] == "forge.compilation-lifetimes.v1"],
        profile, receipt, contract=contract, execution="driver", mode=row["mode"],
        optimization=row["optimization"])
    return result["record"]["releases"] if result["record"] is not None else []


# Also used by the retained IR check. These check declarations and committed
# sources, not unretained compiler/tool executable bytes.
validate_build = capture.validate_build
verify_sources = capture.verify_sources
validate_tools = capture.validate_tools


def expected_cells(repetitions):
    expected = {}
    for workload in WORKLOADS:
        family, target = workload.rsplit("-", 1)
        for repetition in range(1, repetitions + 1):
            optimizations = ("O0", "O2") if repetition % 2 else ("O2", "O0")
            roles = ("baseline", "candidate") if repetition % 2 else ("candidate", "baseline")
            for optimization in optimizations:
                for role in roles:
                    name = f"{role}-{workload}-{optimization}-r{repetition}"
                    expected[name] = {"id": name, "role": role, "workload": workload,
                                      "family": family, "target": int(target),
                                      "optimization": optimization, "repetition": repetition}
    return expected


def validate_order(plan, results, expected):
    require(isinstance(plan, list) and isinstance(results, list)
            and [cell["id"] for cell in plan] == list(expected)
            and [cell["id"] for cell in results] == list(expected),
            "missing, duplicate or reordered comparison cell")
    for cell in plan:
        validate_selection(cell, expected[cell["id"]])
        require(set(cell) == set(expected[cell["id"]]) | {"status"} and cell["status"] == "not-run",
                "planned cell differs from original capture contract")
    previous_end = 0
    for row in results:
        validate_selection(row, expected[row["id"]])
        receipt = row["receipt"]
        start, end = receipt["started_unix_ns"], receipt["completion_detected_unix_ns"]
        require(observation.integer(start, positive=True) and observation.integer(end, positive=True)
                and previous_end <= start <= end, "observed experiment order differs from serial plan")
        previous_end = end


def validate_invocation(manifest):
    invocation = manifest["invocation"]
    require(isinstance(invocation, list) and all(isinstance(arg, str) for arg in invocation)
            and len(invocation) >= 2, "invalid capture invocation")
    capture.absolute_path(invocation[0], "capture Python executable")
    producer = capture.DIRECTORY + "/capture.py"
    require(invocation[1] in {producer, str(Path(manifest["sources"]["candidate"]["root"]) / producer)},
            "capture invocation selects a different producer")
    expected = {"--" + role + "-" + suffix: source[field]
                for role, source in manifest["sources"].items()
                for suffix, field in (("source", "root"), ("driver", "driver"))}
    expected.update({"--llvm-bin": manifest["llvm_bin"], "--startup": manifest["archive_paths"]["startup"],
                     "--runtime": manifest["archive_paths"]["runtime"], "--out": manifest["capture_root"]})
    pairs = invocation[2:]
    require(len(pairs) % 2 == 0 and len(set(pairs[::2])) == len(pairs[::2]),
            "duplicate or invalid capture argument")
    actual = dict(zip(pairs[::2], pairs[1::2]))
    repetitions = manifest["configuration"]["repetitions"]
    if "--repetitions" in actual or repetitions != 3:
        expected["--repetitions"] = str(repetitions)
    require(actual == expected, "capture invocation differs from source/tool/comparison declarations")


def validate_workloads(root, manifest):
    # The unchanged historical generator supplies the assembly/count oracle;
    # process commands and PE identities are reconstructed here independently.
    require(digest(ROOT / "tests/benchmarks/compilation/workloads.py")
            == capture.PRODUCERS["tests/benchmarks/compilation/workloads.py"],
            "historical workload generator unavailable")
    llvm = Path(manifest["llvm_bin"])
    workloads = {}
    for name in WORKLOADS:
        family, target = name.rsplit("-", 1)
        assembly, facts = generate(Workload(family, int(target)))
        directory = root / "inputs" / name
        original = Path(manifest["capture_root"]) / "inputs" / name
        require((directory / "input.s").read_bytes() == assembly.encode(),
                "retained assembly differs from selected workload")
        commands = [[str(llvm / "llvm-mc"), "-triple=x86_64-pc-windows-msvc", "-filetype=obj",
                     str(original / "input.s"), "-o", str(original / "input.obj")],
                    [str(llvm / "lld-link"), "/threads:1", "/nodefaultlib", "/timestamp:0", "/opt:noref",
                     "/opt:noicf", "/entry:entry", "/subsystem:console", "/out:" + str(original / "input.exe"),
                     str(original / "input.obj")]]
        facts.update(assembly_sha256=hashlib.sha256(assembly.encode()).hexdigest(), commands=commands,
                     pe=pe_inventory(directory / "input.exe"))
        require(read(directory / "workload.json") == facts, "workload identity or tool command differs")
        workloads[name] = facts
    return workloads


def validate_output(root, row):
    capture.valid_digest(row["output_sha256"], "retained object")
    output = root / "objects" / (row["output_sha256"] + ".o")
    require(row["retained_output"] == str(output.relative_to(root))
            and observation.integer(row["output_bytes"], positive=True)
            and output.stat().st_size == row["output_bytes"] and digest(output) == row["output_sha256"],
            "retained native object identity mismatch")


def validate_selection(row, expected):
    require(all(row.get(key) == value and type(row.get(key)) is type(value)
                for key, value in expected.items()), "cell identity differs from planned selection")


def validate_command(row, manifest):
    root = Path(manifest["capture_root"])
    capture.absolute_path(manifest["capture_root"], "capture root")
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
    require(manifest["native_guest_qualification"] is False and manifest["mode"] == "object",
            "object experiment claims native guest qualification")
    config = plan["configuration"]
    require(config == manifest["configuration"] and type(config.get("repetitions")) is int
            and config["repetitions"] in (1, 2, 3)
            and {key: value for key, value in config.items() if key != "repetitions"} == capture.CONFIGURATION,
            "invalid comparison configuration")
    expected = expected_cells(config["repetitions"])
    validate_order(plan["cells"], results, expected)
    require(completion["status"] == "passed" and completion["observed_cells"] == len(expected)
            and completion["expected_cells"] == len(expected) and not completion["failed_cells"]
            and completion["native_guest_qualification"] is False,
            "capture did not finish all planned cells")
    history = capture.History(history)
    source_history = capture.verify_history(history)
    sources = verify_sources(manifest, history)
    toolchain = validate_tools(manifest)
    validate_invocation(manifest)
    workloads = validate_workloads(root, manifest)
    observation_contracts = {role: contracts.resolve_observation_contract(
        source["revision"], history=history, source_sha256=source["source_sha256"])
        for role, source in manifest["sources"].items()}
    validated = {}
    for row in results:
        validate_selection(row, expected[row["id"]])
        require(row["mode"] == manifest["mode"], "run mode differs from capture contract")
        validate_command(row, manifest)
        run = root / "runs" / row["id"]
        require(row == read(run / "receipt.json"), "aggregate differs from raw per-run receipt")
        contract = observation_contracts[row["role"]]
        profile, diagnostics, lifetimes = observation.read_streams(root, row, contract)
        require(profile is not None, "missing final compiler profile")
        receipt = row["receipt"]
        observation.validate_samples(receipt, config)
        observation.validate_cleanup(receipt, True, [])
        observation.validate_profile(profile, receipt, row)
        observation.validate_diagnostics(diagnostics, {"diagnostics": observation.parse_diagnostic_contract(
            manifest["sources"][row["role"]]["diagnostic_contract"])})
        observation.validate_outcome(row, profile, diagnostics, config, root)
        require(row["profile"] == observation.normalize(profile, receipt), "profile attribution differs from raw stream")
        workload = workloads[row["workload"]]
        require(row["input_sha256"] == workload["pe"]["sha256"], "changed workload input")
        for actual, predicted in (("recovered_functions", "expected_reachable_functions"),
                                  ("recovered_instructions", "expected_reachable_instructions"),
                                  ("call_graph_edges", "expected_call_edges")):
            require(profile["counts"][actual] == workload[predicted], "recovered graph differs from input declaration")
        validate_output(root, row)
        releases = validate_releases(lifetimes, profile, row, contract, receipt)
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
            "validation": validation_identity(),
            "validated_object_pairs": len(validated) // 2,
            "matching_count_vectors": len(validated) // 2,
            "candidate_release_sequences": sum(bool(value["releases"]) for value in validated.values()),
            "capture_contract": capture.CONTRACT_ID, "source_history": source_history,
            "producer_verification": sources, "toolchain_verification": toolchain,
            "planned_and_observed_order_verified": True,
            "replay_sha256": digest(Path(__file__)),
            "capture_contract_sha256": digest(Path(capture.__file__)),
            "lifetime_validator_sha256": digest(Path(validate_lifetimes.__file__)),
            "observation_validator_sha256": digest(ROOT / "tests/benchmarks/compilation/validate_observations.py"),
            "source_revisions": {role: source["revision"] for role, source in manifest["sources"].items()},
            "comparisons": comparisons,
            "limitations": list(observation.LIMITATIONS) + list(capture.LIMITATIONS) + [
                "Linux x86_64 compiler processes generated ARM64 Mach-O objects; no translated guest was executed.",
                "Release events report completed destructors; they are not allocator-reclamation or unique-residency measurements.",
                f"{config['repetitions']} repeated pairs do not establish a precise small timing effect. No profile-off overhead estimate is subtracted."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = replay(args.capture, args.history)
    except (KeyError, OSError, TypeError, ValueError, capture.MissingEvidence) as error:
        result = {"schema": "forge.backend-lifetimes-comparison.v1", "status": "failed",
                  "native_guest_qualification": False, "error": str(error)}
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
