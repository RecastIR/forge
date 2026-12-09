"""Opt-in same-process campaign/reference/storage scaling measurements.

Each reference call still creates and releases a fresh Unicorn instance. The
profiled phase sample is separate from unprofiled throughput measurements.
"""

import argparse
import gzip
import json
from pathlib import Path
import platform
import resource
import statistics
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "tests/differential"), str(ROOT / "tests/integration")]
import campaign
import campaign_execution as execution
from unicorn_reference import ReferenceCode, execute


def measure(capture, samples):
    report = json.loads((capture / "report.json").read_bytes())
    selected = next(row for row in report["cases"] if row["name"] == "cpuq_shift32")
    body = bytes.fromhex(selected["specimen_hex"])
    code = ReferenceCode(0x100000, body, len(body), 0x100000)
    result = {"schema": "forge.cpu3f-campaign-costs.v1", "source_revision": report["source_revision"],
              "capture_sha256": campaign.file_digest(capture / "report.json"),
              "measurement_source_sha256": campaign.file_digest(__file__),
              "host": platform.platform(), "python": sys.version,
              "scope": "explicit synthetic scaling parameters; actual reference execution; no registry mutation or qualification evidence",
              "process_policy": "same process repetitions, fresh Unicorn per input; no OS file-cache eviction",
              "startup_samples": [], "scaling": [], "native_batch_scaling": []}
    for _ in range(samples):
        start = time.monotonic()
        command = [sys.executable, "-B", "-c", "import unicorn; assert unicorn.__version__ == '2.1.4'"]
        completed = subprocess.run(command, capture_output=True, check=False)
        result["startup_samples"].append({"seconds": time.monotonic() - start,
            "argv": command, "exit_code": completed.returncode, "stderr": completed.stderr.decode()})
    for count in (32, 256, 1024, 4096):
        rows = []
        for _ in range(samples):
            start = time.monotonic()
            definition = campaign.definition("cpuq_shift32", count, 0x3f, "mixed")
            generation = time.monotonic() - start
            reference = execution.observe_reference(definition, code)
            campaign.require(reference["summary"]["status"] == "complete", "reference scaling sample disagreed")
            start = time.monotonic()
            payload = campaign.canonical({"definition": definition, "reference": reference})
            serialization = time.monotonic() - start
            start = time.monotonic()
            compressed = gzip.compress(payload, compresslevel=6, mtime=0)
            compression = time.monotonic() - start
            start = time.monotonic()
            replay = json.loads(gzip.decompress(compressed))
            campaign.validate_matrix(replay["definition"], replay["reference"]["rows"])
            validation = time.monotonic() - start
            rows.append({"generation_seconds": generation, "reference_seconds": reference["elapsed_seconds"],
                         "serialization_seconds": serialization, "compression_seconds": compression,
                         "replay_seconds": validation, "raw_bytes": len(payload), "gzip_bytes": len(compressed)})
        result["scaling"].append({"inputs": count, "samples": rows,
                                  "median": {key: statistics.median(row[key] for row in rows) for key in rows[0]}})
    definition = campaign.definition("cpuq_shift32", 1024, 0x3f)
    executable = capture / selected["executions"]["forge-linux-o2"]["executable"]["path"]
    for batch_size in (1, 32, 128, 256):
        samples_out = []
        for _ in range(samples):
            start = time.monotonic()
            observed = execution.observe_batches(definition, executable, batch_size=batch_size)
            campaign.require(observed["summary"]["status"] == "complete", "native batch sample disagreed")
            samples_out.append({"seconds": time.monotonic() - start, "subprocesses": len(observed["batches"]),
                                "observations": observed["summary"]["completed_observations"]})
        result["native_batch_scaling"].append({"inputs": 1024, "batch_size": batch_size, "samples": samples_out})

    phases = {}
    names = {"__new__": "creation", "__init__": "creation", "mem_map": "mapping",
             "mem_write": "mapping_and_input_initialization", "reg_write": "architectural_initialization",
             "emu_start": "execution", "reg_read": "extraction", "mem_read": "extraction",
             "query": "completion_check", "release_handle": "cleanup"}
    active = []

    def profile(frame, event, arg):
        if event == "call" and "/unicorn/" in frame.f_code.co_filename and frame.f_code.co_name in names and not active:
            active.append((frame, names[frame.f_code.co_name], time.perf_counter()))
        elif event == "return" and active and active[0][0] is frame:
            _, category, start = active.pop()
            row = phases.setdefault(category, {"seconds": 0.0, "calls": 0})
            row["seconds"] += time.perf_counter() - start
            row["calls"] += 1

    inputs = campaign.generated_inputs("cpuq_shift32", 256, 0x3f)
    started = time.monotonic()
    sys.setprofile(profile)
    try:
        for a, b in inputs:
            campaign.require(execute(code, a, b).result == campaign.pilot.expected("cpuq_shift32", a, b),
                             "profiled reference disagreed")
    finally:
        sys.setprofile(None)
    result["reference_phases"] = {"inputs": len(inputs), "phases": phases,
                                  "profiled_total_seconds": time.monotonic() - started,
                                  "scope": "outermost named Unicorn Python methods, includes their native calls; remaining Python/compare overhead separate"}
    result["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--samples", type=int, default=3)
    args = parser.parse_args()
    campaign.require(1 <= args.samples <= 5, "samples must be 1..5")
    result = measure(args.capture.resolve(), args.samples)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "scaling_rows": len(result["scaling"])}))
