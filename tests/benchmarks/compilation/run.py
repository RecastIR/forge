"""Opt-in native compilation scalability experiment; no performance CI gate."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time

from measure import measure
from contracts import BUILD1A_SOURCE_CONTRACT, resolve_contract
from validate_lifetimes import BUILD1A, LIFETIME_SCHEMA, profile_contract, validate_lifetimes
from validate_observations import compiler_records
from workloads import FAMILIES, Workload, build, pe_inventory


ROOT = Path(__file__).resolve().parents[3]
BASELINE = "2f27727a35f56a1d9977e38c3af7a4a58bffe594"


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            result.update(chunk)
    return result.hexdigest()


def capture(argv):
    result = subprocess.run([str(arg) for arg in argv], capture_output=True, text=True,
                            timeout=30, check=False)
    return {"argv": [str(arg) for arg in argv], "returncode": result.returncode,
            "stdout": result.stdout, "stderr": result.stderr}


def write_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    temporary.replace(path)


def records(text, contract=None):
    return compiler_records(text, contract)


def qualify(receipt, stderr, workload, mode=None, optimization=None, *, contract=None):
    result = {"status": "measurement-error", "profile": None, "diagnostics": [], "validation_errors": []}
    try:
        found = records(stderr, contract)
    except ValueError as error:
        result["validation_errors"].append(str(error))
        return result
    profiles = [row for row in found if row.get("schema") == "forge.compilation-profile.v1"]
    diagnostics = [row for row in found if row.get("schema") == "forge.compilation-diagnostic.v1"]
    result.update(profile=profiles[0] if len(profiles) == 1 else None, diagnostics=diagnostics)
    if profile_contract(contract) == BUILD1A:
        lifetimes = [row for row in found if row["schema"] == LIFETIME_SCHEMA]
        try:
            lifetime = validate_lifetimes(lifetimes, result["profile"], receipt, contract=contract,
                                          execution="driver", mode=mode, optimization=optimization)
            result["lifetimes"] = lifetime["record"]
        except ValueError as error:
            result["validation_errors"].append(str(error))
            return result
    if receipt["stop_reason"]:
        result["status"] = receipt["stop_reason"]
        return result
    if len(profiles) != 1:
        result["validation_errors"].append("expected exactly one completed compiler profile")
        return result
    profile = profiles[0]
    if profile.get("pid") != receipt["pid"]:
        result["validation_errors"].append("profile PID differs from the measured compiler")
    if profile.get("success") is not (receipt["returncode"] == 0):
        result["validation_errors"].append("profile success contradicts process exit")
    counts = profile.get("counts", {})
    stages = profile.get("stages", [])
    if len([row for row in stages if row.get("stage") == "compilation"]) != 1:
        result["validation_errors"].append("missing unique total compilation interval")
    for row in stages:
        if not row.get("complete") or not math.isfinite(row.get("wall_seconds", -1)) or row.get("wall_seconds", -1) < 0:
            result["validation_errors"].append("invalid or incomplete stage timing")
        if row.get("end_unix_ns", 0) < row.get("start_unix_ns", 1):
            result["validation_errors"].append("system clock moved backwards during a stage")
        samples = [item for item in receipt["samples"]
                   if row.get("start_unix_ns", 0) <= item.get("scan_start_unix_ns", item["unix_ns"])
                   and item.get("scan_end_unix_ns", item["unix_ns"]) <= row.get("end_unix_ns", 0)]
        row["process_group_sample_count"] = len(samples)
        row["sampled_process_group_peak_rss_bytes"] = max((item["rss_bytes"] for item in samples), default=None)
    if workload.get("catalogue_functions") is not None and counts.get("catalogue_functions") is not None:
        if counts["catalogue_functions"] != workload["catalogue_functions"]:
            result["validation_errors"].append("function catalogue differs from retained .pdata count")
    if counts.get("recovered_functions") is not None and "expected_reachable_functions" in workload:
        expectations = {"recovered_functions": "expected_reachable_functions",
                        "recovered_instructions": "expected_reachable_instructions",
                        "call_graph_edges": "expected_call_edges"}
        for observed, expected in expectations.items():
            if expected in workload and counts.get(observed) != workload[expected]:
                result["validation_errors"].append(f"{observed}: observed {counts.get(observed)}, source graph expects {workload[expected]}")
    if receipt["sampling_errors"]:
        result["validation_errors"].extend(receipt["sampling_errors"])
    if result["validation_errors"]:
        return result
    if receipt["returncode"]:
        result["status"] = diagnostics[-1].get("category", "compiler-failure") if diagnostics else "compiler-failure"
        return result
    if any(row.get("failed") for row in stages):
        result["validation_errors"].append("successful profile contains a failed stage")
        return result
    if mode:
        required_stages = {"compilation", "input_parsing", "function_discovery", "recovery",
                           "group_analysis", "ir_construction", "ir_verification", "ir_serialization"}
        if mode in {"object", "native"}:
            required_stages.update({"code_generation", "native_publication"})
        if mode == "native":
            required_stages.add("native_linking")
        if optimization == "O2":
            required_stages.add("optimization")
        if optimization == "O0" and any(row["stage"] == "optimization" for row in stages):
            result["validation_errors"].append("unoptimized cell unexpectedly ran optimization")
            return result
        if not required_stages.issubset({row["stage"] for row in stages}):
            result["validation_errors"].append("successful profile omitted required pipeline stages")
            return result
    required = ("recovered_functions", "recovered_instructions", "recovered_basic_blocks",
                "recovered_code_bytes", "llvm_instructions", "serialized_ir_bytes")
    if any(not isinstance(counts.get(key), int) or counts[key] <= 0 for key in required):
        result["validation_errors"].append("successful compilation omitted required positive counters")
        return result
    result["status"] = "passed"
    n, functions, code = (counts[key] for key in ("recovered_instructions", "recovered_functions", "recovered_code_bytes"))
    observed_peak = max([receipt["sampled_process_group_peak_rss_bytes"]] +
                        [row["parent_lifetime_peak_rss_end_bytes"] for row in stages
                         if row.get("parent_lifetime_peak_rss_end_bytes") is not None])
    result["amplification"] = {
        "observed_end_to_end_rss_estimate_bytes": observed_peak,
        "rss_estimate_bytes_per_recovered_instruction": observed_peak / n,
        "rss_estimate_bytes_per_recovered_function": observed_peak / functions,
        "llvm_instructions_per_guest_instruction": counts["llvm_instructions"] / n,
        "serialized_ir_bytes_per_recovered_code_byte": counts["serialized_ir_bytes"] / code,
        "native_object_bytes_per_recovered_code_byte": counts["native_object_bytes"] / code if counts.get("native_object_bytes") is not None else None,
        "native_object_text_bytes_per_recovered_code_byte": counts["native_object_text_bytes"] / code if counts.get("native_object_text_bytes") is not None else None,
        "final_executable_bytes_per_recovered_code_byte": counts["final_executable_bytes"] / code if counts.get("final_executable_bytes") is not None else None,
        "guest_instructions_per_second": n / receipt["wall_seconds"],
    }
    return result


def inventory(args):
    revision = capture(["git", "-C", ROOT, "rev-parse", "HEAD"])
    status = capture(["git", "-C", ROOT, "status", "--porcelain=v1"])
    commands = [["uname", "-a"], [args.llvm_bin / "llvm-config", "--version"],
                [args.llvm_bin / "llvm-config", "--host-target"],
                [args.llvm_bin / "clang", "--version"], ["cmake", "--version"]]
    for tool in ("llvm-mc", "lld-link", "opt", "llc"):
        commands.append([args.llvm_bin / tool, "--version"])
    if platform.system() == "Darwin":
        commands.extend([["sw_vers"], ["sysctl", "hw.model", "hw.pagesize", "hw.ncpu", "hw.memsize", "machdep.cpu.brand_string"],
                         ["xcodebuild", "-version"], ["xcrun", "clang++", "--version"],
                         ["xcrun", "--sdk", "macosx", "--show-sdk-version"],
                         ["xcrun", "ld", "-version_details"]])
    result = {"schema": "forge.compilation-experiment.v1", "audited_baseline": BASELINE,
              "measurement_revision": revision["stdout"].strip(), "git_status": status,
              "started_utc": datetime.now(timezone.utc).isoformat(),
              "platform": platform.platform(), "architecture": platform.machine(),
              "native_darwin_arm64": platform.system() == "Darwin" and platform.machine() == "arm64",
              "page_bytes": os.sysconf("SC_PAGE_SIZE"), "cpu_count": os.cpu_count(),
              "installed_memory_bytes": os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
              if platform.system() == "Linux" else int(capture(["sysctl", "-n", "hw.memsize"])["stdout"]),
              "load_before": list(os.getloadavg()), "python": sys.version,
              "toolchain": [capture(command) for command in commands],
              "producer_sha256": {path.name: digest(path) for path in Path(__file__).parent.glob("*.py")},
              "source_sha256": {name: digest(ROOT / name) for name in BUILD1A_SOURCE_CONTRACT},
              "binary_sha256": {str(path): digest(path) for path in (args.driver, args.startup, args.runtime)},
              "configuration": {key: str(value) if isinstance(value, Path) else value for key, value in vars(args).items()},
              "run_id": os.environ.get("GITHUB_RUN_ID"), "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT")}
    if revision["returncode"] or status["returncode"] or status["stdout"].strip():
        raise ValueError("measurements require a clean committed checkout")
    for row in result["toolchain"]:
        if row["returncode"]:
            raise ValueError("tool inventory failed: " + " ".join(row["argv"]))
    version = result["toolchain"][1]["stdout"].strip()
    if version != "23.1.5":
        raise ValueError("this baseline is qualified against pinned LLVM 23.1.5")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("driver", "llvm-bin", "startup", "runtime", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--sizes", default="1000,10000,100000,1000000")
    parser.add_argument("--families", default=",".join(FAMILIES))
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--repeat-max-target", type=int, default=10000)
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--interval", type=float, default=0.02)
    parser.add_argument("--memory-limit-mib", type=int, default=4096)
    parser.add_argument("--total-seconds", type=float, default=1200)
    parser.add_argument("--mode", choices=("native", "object", "ir"), default="native")
    for control in ("functions", "body", "fanout", "data-bytes"):
        parser.add_argument("--" + control, type=int, default=0,
                            help="explicit generator override; use with the selected family")
    parser.add_argument("--inputs", type=Path, help="JSON list of local open-source PE paths and provenance")
    args = parser.parse_args()
    for name in ("driver", "llvm_bin", "startup", "runtime", "out"):
        setattr(args, name, getattr(args, name).resolve())
    if args.out.exists() or args.repetitions < 1 or args.repetitions > 10 or args.memory_limit_mib < 128:
        parser.error("use a fresh output directory, 1..10 repetitions and at least 128 MiB budget")
    sizes = [int(item) for item in args.sizes.split(",")]
    families = args.families.split(",")
    for family in families:
        for target in sizes:
            Workload(family, target, args.functions, args.body, args.fanout, args.data_bytes).validate()
    input_specs = [(f"{family}-{target}", Workload(family, target, args.functions, args.body,
                                                args.fanout, args.data_bytes))
                   for target in sizes for family in families]
    if args.inputs:
        external = json.loads(args.inputs.read_text())
        if not isinstance(external, list):
            parser.error("external input manifest must be a JSON list")
        for item in external:
            if not isinstance(item, dict) or not all(item.get(key) for key in
                    ("id", "path", "sha256", "license", "source_revision")):
                parser.error("external input requires id/path/sha256/license/source_revision")
        input_specs = [(item["id"], item) for item in external] + input_specs
    names = [name for name, _ in input_specs]
    if len(set(names)) != len(names) or any(not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}", name) for name in names):
        parser.error("input IDs must be unique safe basenames of at most 100 characters")
    args.out.mkdir(parents=True)
    manifest = inventory(args)
    contract = resolve_contract(manifest)
    write_json(args.out / "manifest.json", manifest)
    results = []
    begun = time.monotonic()
    for name, spec in input_specs:
        if time.monotonic() - begun >= args.total_seconds:
            results.append({"id": name, "status": "not-run-total-experiment-budget"})
            write_json(args.out / "results.json", results)
            continue
        try:
            if isinstance(spec, Workload):
                target = spec.target
                image, workload = build(spec, args.out / "inputs" / name,
                                        args.llvm_bin / "llvm-mc", args.llvm_bin / "lld-link")
            else:
                target = 0
                directory = args.out / "inputs" / name
                directory.mkdir(parents=True)
                image = directory / "input.exe"
                shutil.copyfile(Path(spec["path"]).resolve(), image)
                workload = {"schema": "forge.compilation-workload.v1", "provenance": spec,
                            "pe": pe_inventory(image)}
                workload.update({key: spec[key] for key in ("catalogue_functions",
                                 "expected_reachable_functions", "expected_reachable_instructions",
                                 "expected_call_edges") if key in spec})
                if spec["sha256"] != workload["pe"]["sha256"]:
                    raise ValueError("external input identity mismatch: " + name)
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            results.append({"id": name, "status": "input-build-failure", "error": str(error)})
            write_json(args.out / "results.json", results)
            continue
        write_json(args.out / (name + "-input.json"), workload)
        repetitions = args.repetitions if target <= args.repeat_max_target else 1
        for repetition in range(repetitions):
            # Alternate order to avoid always assigning a warm machine to O2.
            optimizations = ("O0",) if args.mode == "ir" else (("O0", "O2") if repetition % 2 == 0 else ("O2", "O0"))
            for optimization in optimizations:
                cell = f"{name}-{optimization}-r{repetition + 1}"
                directory = args.out / "runs" / cell
                if time.monotonic() - begun >= args.total_seconds:
                    results.append({"id": cell, "status": "not-run-total-experiment-budget"})
                    continue
                output = directory / "work" / "program"
                argv = [args.driver, image, output, args.llvm_bin / "opt", args.llvm_bin / "llc",
                        args.startup, args.runtime, optimization, args.mode]
                receipt = measure(argv, directory, timeout=args.timeout, interval=args.interval,
                                  memory_limit=args.memory_limit_mib * 1024**2)
                outcome = qualify(receipt, (directory / "stderr.txt").read_text(errors="replace"),
                                  workload, args.mode, optimization, contract=contract)
                row = {"id": cell, "workload": name, "target": target,
                       "optimization": optimization, "repetition": repetition + 1,
                       "input_sha256": workload["pe"]["sha256"], "mode": args.mode,
                       "receipt": receipt, **outcome}
                if output.is_file():
                    row["output_sha256"] = digest(output)
                    row["output_bytes"] = output.stat().st_size
                    expected = (outcome.get("profile") or {}).get("counts", {}).get(
                        {"native": "final_executable_bytes", "object": "native_object_bytes", "ir": "serialized_ir_bytes"}[args.mode])
                    if expected != row["output_bytes"] or row["output_bytes"] <= 0:
                        row["validation_errors"].append("published size differs from artifact counter")
                        row["status"] = "measurement-error"
                elif row["status"] == "passed":
                    row["validation_errors"].append("successful compilation did not publish an output")
                    row["status"] = "measurement-error"
                if receipt["returncode"] and output.exists():
                    row["validation_errors"].append("failed compilation published a new output")
                    row["status"] = "measurement-error"
                write_json(directory / "receipt.json", row)
                results.append(row)
                write_json(args.out / "results.json", results)
                print(cell + ": " + row["status"] + f' ({receipt["wall_seconds"]:.3f}s)', flush=True)
                # Products are reproducible and sizes/hashes are retained. Keep
                # stdout/stderr/raw receipts, avoiding accumulated native disk use.
                shutil.rmtree(directory / "work")
    write_json(args.out / "completion.json", {
        "completed_utc": datetime.now(timezone.utc).isoformat(), "cells": len(results),
        "statuses": {status: sum(row["status"] == status for row in results)
                     for status in sorted({row["status"] for row in results})},
        "wall_seconds": time.monotonic() - begun, "load_after": list(os.getloadavg()),
        "native_environment": manifest["native_darwin_arm64"],
        "successful_native_cells": sum(row["status"] == "passed" and row.get("mode") == "native" for row in results),
    })
    return 1 if any(row["status"] in {"measurement-error", "internal", "compiler-failure", "input-build-failure"} for row in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
