"""Replay the original BUILD.1a IR evidence against its validated object capture.

This bounded consumer reuses the ordinary profile/lifetime validators. The IR
producer did not retain independent process PID, timing or resource receipts;
those missing observations are never synthesized from the compiler profile.
"""

import argparse
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(ROOT / "tests/benchmarks/compilation"))
sys.path.insert(0, str(ROOT / "docs/research"))
import contracts
from evidence_revisions import History, MissingEvidence
import replay as object_replay
import validate_lifetimes
import validate_observations as observation


IR_PRODUCER_SHA256 = "c9f0d69f2e2b0adbc2d67999d2a10e90c902548474960a3440e6eae0af58b630"
IR_OUTPUT_DIRECTORY = "lifetimes-ir-equivalence-22702b8"
NATIVE_COUNTERS = {"optimized_bitcode_bytes", "native_object_bytes", "native_object_text_bytes",
                   "final_executable_bytes", "final_executable_text_bytes"}
require = observation.require
read = object_replay.read
digest = object_replay.digest


def validate_run(directory, workload, role, row, manifest, contract, main_counts):
    """Bind one retained invocation without manufacturing observer fields."""
    relative = Path("runs") / (workload + "-" + role)
    expected_keys = {"role", "argv", "returncode", "stdout_sha256", "stderr_sha256",
                     "stdout_path", "stderr_path", "profile", "ir_sha256", "ir_bytes",
                     "retained_ir", "passed"}
    require(set(row) == expected_keys and row["role"] == role, "IR invocation role/schema mismatch")
    require(row == read(directory / relative / "receipt.json"), "IR aggregate differs from raw receipt")
    capture_root = Path(manifest["capture_root"])
    output_root = capture_root.parent / IR_OUTPUT_DIRECTORY
    llvm = Path(manifest["llvm_bin"])
    expected_argv = [manifest["sources"][role]["driver"],
                     str(capture_root / "inputs" / workload / "input.exe"),
                     str(output_root / relative / "guest.ll"), str(llvm / "opt"), str(llvm / "llc"),
                     manifest["archive_paths"]["startup"], manifest["archive_paths"]["runtime"], "O0", "ir"]
    require(row["argv"] == expected_argv, "IR command differs from its selected role/input/output")
    require(type(row["returncode"]) is int and row["returncode"] == 0 and row["passed"] is True,
            "IR invocation did not report successful completion")
    for stream in ("stdout", "stderr"):
        path = relative / (stream + ".txt")
        require(row[stream + "_path"] == path.as_posix()
                and digest(directory / path) == row[stream + "_sha256"], "IR raw stream identity mismatch")
    require(not (directory / relative / "stdout.txt").read_bytes(), "unexpected IR stdout")
    records = observation.compiler_records((directory / relative / "stderr.txt").read_text(), contract)
    profiles = [record for record in records if record["schema"] == observation.PROFILE_SCHEMA]
    require(len(profiles) == 1 and records[-1] is profiles[0], "IR stream lacks unique final profile")
    profile = profiles[0]
    require(profile == row["profile"] and profile["success"] is True, "IR profile differs from receipt")
    require(not any(record["schema"] == observation.DIAGNOSTIC_SCHEMA for record in records),
            "successful retained IR unexpectedly contains a diagnostic")
    require(isinstance(row["ir_sha256"], str) and len(row["ir_sha256"]) == 64
            and all(character in "0123456789abcdef" for character in row["ir_sha256"]),
            "invalid retained IR digest")
    retained = Path("ir") / (row["ir_sha256"] + ".ll")
    require(row["retained_ir"] == retained.as_posix()
            and type(row["ir_bytes"]) is int and row["ir_bytes"] > 0
            and (directory / retained).stat().st_size == row["ir_bytes"]
            and digest(directory / retained) == row["ir_sha256"], "retained IR bytes differ from receipt")
    receipt = {"returncode": row["returncode"]}
    selection = {"mode": "ir", "optimization": "O0", "status": "passed",
                 "output_bytes": row["ir_bytes"], "output_sha256": row["ir_sha256"]}
    observation.validate_profile(profile, receipt, selection, allow_unmeasured=True)
    lifetime = validate_lifetimes.validate_lifetimes(
        [record for record in records if record["schema"] == observation.LIFETIME_SCHEMA],
        profile, receipt, contract=contract, execution="driver", mode="ir",
        optimization="O0", profiling=True, allow_unmeasured=True)
    require(all(profile["counts"][name] == value for name, value in main_counts.items()
                if name not in NATIVE_COUNTERS), "IR frontend counts differ from validated object capture")
    return {"role": role, "ir_sha256": row["ir_sha256"], "ir_bytes": row["ir_bytes"],
            "counts": profile["counts"], "lifetimes": lifetime}, {
                relative / "receipt.json", relative / "stdout.txt", relative / "stderr.txt", retained}


def validate_comparison(capture, directory, manifest, role_contracts):
    """Validate IR declarations after the caller has validated the main capture."""
    capture, directory = Path(capture), Path(directory)
    report = read(directory / "comparison.json")
    require(report["schema"] == "forge.backend-lifetimes-ir-comparison.v1"
            and report["mode"] == "ir" and report["optimization"] == "O0"
            and report["native_guest_qualification"] is False and report["resource_measurement"] is False
            and report["complete"] is True and report["passed"] is True
            and type(report["timeout_seconds"]) is int and report["timeout_seconds"] == 30,
            "unexpected original IR comparison contract")
    require(report["capture_manifest_sha256"] == digest(capture / "manifest.json"),
            "IR comparison belongs to another object capture")
    require(report["script_sha256"] == IR_PRODUCER_SHA256
            and digest(directory / "capture_ir.py") == IR_PRODUCER_SHA256,
            "unqualified retained IR capture producer")
    expected_sources = {role: {key: source[key] for key in ("revision", "driver", "driver_sha256")}
                        for role, source in manifest["sources"].items()}
    require(report["sources"] == expected_sources, "IR producer identities differ from validated object capture")
    require([pair["workload"] for pair in report["pairs"]] == list(object_replay.WORKLOADS),
            "IR planned workload inventory or order differs")
    main_rows = {row["id"]: row for row in read(capture / "results.json")}
    expected_files = {Path("capture_ir.py"), Path("comparison.json")}
    verified = []
    for pair in report["pairs"]:
        workload = pair["workload"]
        require(set(pair) == {"workload", "input_sha256", "runs", "identical_ir", "identical_counts", "passed"}
                and pair["passed"] is True and pair["identical_ir"] is True
                and pair["identical_counts"] is True, "invalid IR pair outcome/schema")
        require(pair["input_sha256"] == digest(capture / "inputs" / workload / "input.exe"),
                "IR input differs from retained immutable PE")
        require([row["role"] for row in pair["runs"]] == ["baseline", "candidate"],
                "IR pair role inventory or order differs")
        runs = []
        for role, row in zip(("baseline", "candidate"), pair["runs"]):
            result, files = validate_run(directory, workload, role, row, manifest, role_contracts[role],
                                         main_rows[f"{role}-{workload}-O0-r1"]["profile"]["counts"])
            runs.append(result)
            expected_files.update(files)
        require(runs[0]["ir_sha256"] == runs[1]["ir_sha256"]
                and runs[0]["counts"] == runs[1]["counts"], "paired IR bytes or complete count vectors differ")
        verified.append({"workload": workload, "input_sha256": pair["input_sha256"],
                         "identical_ir": True, "identical_counts": True, "runs": runs})
    identities = read(directory / "files.json")
    require(set(identities) == {path.as_posix() for path in expected_files}, "IR retained inventory differs")
    require({path.relative_to(directory) for path in directory.rglob("*") if path.is_file()}
            == expected_files | {Path("files.json")}, "unexpected or missing retained IR file")
    for path, expected in identities.items():
        require(digest(directory / path) == expected, "IR retained file digest mismatch: " + path)
    return verified


def verify(capture, directory, history):
    main_result = object_replay.replay(capture, history)
    manifest = read(Path(capture) / "manifest.json")
    historical = History(history)
    role_contracts = {role: contracts.resolve_observation_contract(
        source["revision"], history=historical, source_sha256=source["source_sha256"])
        for role, source in manifest["sources"].items()}
    pairs = validate_comparison(capture, directory, manifest, role_contracts)
    validation = object_replay.validation_identity(
        extra_dependencies=(Path(__file__).relative_to(ROOT).as_posix(),))
    return {"schema": "forge.backend-lifetimes-ir-verification.v1", "status": "passed",
            "validation": validation,
            "source_revisions": main_result["source_revisions"],
            "object_capture_validated_cells": main_result["validated_cells"],
            "ir_comparison_sha256": digest(Path(directory) / "comparison.json"),
            "validated_invocations": sum(len(pair["runs"]) for pair in pairs), "pairs": pairs,
            "native_guest_qualification": False, "resource_measurement": False,
            "limitations": [
                "The original IR producer retained no independent observer PID, process interval, wait4 or CPU receipt. Profile/lifetime PID and internal stage ordering are checked without inventing those fields.",
                "Driver/tool executables were not retained; source/build/tool declarations inherit the validated object capture's scope. No unretained executable was rehashed by this offline replay.",
                "The retained IR capture script is bound by its reviewed bytes; it was not part of the measured compiler Git tree.",
                "Exact textual IR/count equality does not execute or independently establish guest semantics."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--ir", type=Path, required=True)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if any(args.output.resolve().is_relative_to(path.resolve()) for path in (args.capture, args.ir)):
        parser.error("verification output must be outside immutable capture directories")
    try:
        result = verify(args.capture, args.ir, args.history)
    except (KeyError, OSError, TypeError, ValueError, MissingEvidence) as error:
        result = {"schema": "forge.backend-lifetimes-ir-verification.v1", "status": "failed", "error": str(error)}
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
