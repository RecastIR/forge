#!/usr/bin/env python3
"""Capture HOST.0's declared, isolated LLVM mechanism inventory without downloads."""

import argparse
from datetime import datetime, timezone
import json
import platform
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parents[1]))
from evidence_revisions import History, sha256
from validate import CONFIG_PATH, read_json, require, validate_config


def run(argv, cwd, timeout=45):
    started = time.monotonic()
    result = {"argv": [str(arg) for arg in argv], "cwd": str(cwd), "timeout_seconds": timeout}
    try:
        completed = subprocess.run(result["argv"], cwd=cwd, capture_output=True, text=True,
                                   timeout=timeout)
        result.update(exit_code=completed.returncode, stdout=completed.stdout,
                      stderr=completed.stderr, timed_out=False)
    except subprocess.TimeoutExpired as error:
        def text(value):
            return value.decode(errors="replace") if isinstance(value, bytes) else (value or "")
        result.update(exit_code=None, stdout=text(error.stdout), stderr=text(error.stderr), timed_out=True)
    result["elapsed_seconds"] = time.monotonic() - started
    return result


def capture(args):
    output = args.output.resolve()
    require(not output.exists(), "output must be new; previous captures must be retained")
    history = History(ROOT)
    producer = history.commit(args.producer)
    require(history.commit("HEAD") == producer, "producer must be the current committed HEAD")
    config = read_json(history.read(producer, CONFIG_PATH))
    validate_config(config)
    require(history.is_ancestor(config["baseline"], producer), "producer must descend from audited main")
    sources = {}
    for path in config["sources"]:
        sources[path] = sha256(history.read(producer, path))
        require(sha256((ROOT / path).read_bytes()) == sources[path], f"dirty producer source: {path}")
    library = args.library.resolve(strict=True)
    require(library.is_file(), "LLVM library must be a regular file")
    output.mkdir(parents=True)
    receipt = {
        "schema": "forge.host0.mechanism-capture.v1", "producer": producer,
        "baseline": config["baseline"], "configuration": config, "source_files": sources,
        "configuration_sha256": sources[CONFIG_PATH], "producer_contract": config["producer_contract"],
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "host": {"system": platform.system(), "release": platform.release(),
                 "version": platform.version(), "machine": platform.machine()},
        "python": {"executable": sys.executable, "version": sys.version,
                   "sha256": sha256(Path(sys.executable).read_bytes())},
        "llvm_library": {"path": str(library), "sha256": sha256(library.read_bytes()),
                         "bytes": library.stat().st_size},
        "source_root": str(ROOT), "output_directory": str(output), "experiments": [],
        "forge_integration": False, "native_target_execution": False,
    }
    for experiment in config["experiments"]:
        row = {"id": experiment["id"], "status": "not_run", "commands": [], "artifacts": {}}
        if experiment["mode"] == "not-run":
            row["reason"] = experiment["prerequisite"]
            receipt["experiments"].append(row)
            continue
        folder = output / experiment["prefix"]
        command = run([sys.executable, "-B", HERE / "llvm_probe.py", "--library", library,
                       "--config", ROOT / CONFIG_PATH, "--input", ROOT / config["input"],
                       "--experiment", experiment["id"], "--output", folder], ROOT)
        row["commands"].append(command)
        row["status"] = "failed"
        row["failure_stage"] = "cross-codegen"
        if command["exit_code"] == 0 and not command["timed_out"]:
            try:
                row["observation"] = read_json(command["stdout"])
                row["status"] = "cross_compiled"
                row.pop("failure_stage")
            except (ValueError, TypeError) as error:
                row["failure_stage"] = "observation-decode"
                row["error"] = str(error)
        if folder.exists():
            for path in sorted(folder.iterdir()):
                require(path.is_file() and not path.is_symlink(), "unexpected artifact type")
                row["artifacts"][str(path.relative_to(output))] = sha256(path.read_bytes())
        receipt["experiments"].append(row)
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"receipt": str(output / "receipt.json"),
                      "outcomes": {r["id"]: r["status"] for r in receipt["experiments"]}}, indent=2))
    return 1 if any(row["status"] == "failed" for row in receipt["experiments"]) else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--producer", required=True, help="Exact committed producer SHA")
    parser.add_argument("--library", type=Path, required=True, help="Explicit existing LLVM 19.1.7 library")
    parser.add_argument("--output", type=Path, required=True, help="New capture directory")
    raise SystemExit(capture(parser.parse_args()))
