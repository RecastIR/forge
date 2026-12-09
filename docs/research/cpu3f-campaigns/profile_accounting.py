#!/usr/bin/env python3
"""Opt-in CPU.3f accounting measurements; synthetic growth is never evidence.

Independent invocations include Python imports. --repeat re-evaluates in one
process, with a fresh validation operation each time. Instrumentation counts
Python file opens and child creation, not kernel I/O performed inside Git.
"""

import argparse
from collections import Counter
import copy
import cProfile
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[3]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(root):
    def git(*arguments):
        return subprocess.check_output(["git", "-C", str(root), *arguments], text=True).strip()

    paths = ["tests/differential/qualification.py", "tests/differential/qualification_observations.py",
             "tests/differential/qualification_evidence.py", "tests/differential/test_qualification.py",
             "tests/differential/manifests.py", "tests/differential/differential.py",
             "tests/differential/qualification-associations.json", "tests/differential/qualification-baseline.json",
             "docs/research/evidence_revisions.py"]
    document = json.loads((root / paths[6]).read_bytes())
    active = {row["observation_contract"] for form in document["forms"] for row in form["associations"]
              if "observation_contract" in row}
    return {
        "revision": git("rev-parse", "HEAD"), "working_tree": git("status", "--porcelain"),
        "sources": {path: digest((root / path).read_bytes()) for path in paths},
        "claims": len(document["forms"]), "obligations": sum(len(row["obligations"]) for row in document["forms"]),
        "retained_contracts": len(document["observation_contracts"]), "active_contracts": len(active),
    }


def scaled(document, cases, dimension, factor):
    """Clone validation data only; this never writes the authoritative registry."""
    document, cases = copy.deepcopy(document), copy.deepcopy(cases)
    if dimension == "claims":
        original = copy.deepcopy(document["forms"])
        for index in range(1, factor):
            for template in original:
                form = copy.deepcopy(template)
                suffix = f".synthetic-{index}"
                form["id"] += suffix
                form["identity"]["context"] += suffix
                for obligation in form["obligations"]:
                    obligation["id"] += suffix
                for association in form["associations"]:
                    association["obligations"] = [name + suffix for name in association["obligations"]]
                document["forms"].append(form)
    elif dimension == "contracts":
        original = copy.deepcopy(document["observation_contracts"])
        for index in range(1, factor):
            for template in original:
                row = copy.deepcopy(template)
                row["id"] += f".synthetic-{index}"
                document["observation_contracts"].append(row)
    elif dimension == "observations":
        # Each added requirement observes the same existing case scope. Synthetic
        # associations amplify accounting, not semantic or instruction coverage.
        for form in document["forms"]:
            originals = copy.deepcopy(form["obligations"])
            for index in range(1, factor):
                suffix = f".synthetic-{index}"
                for template in originals:
                    row = copy.deepcopy(template)
                    row["id"] += suffix
                    form["obligations"].append(row)
                for association in form["associations"]:
                    selected = [name for name in association["obligations"] if ".synthetic-" not in name]
                    association["obligations"].extend(name + suffix for name in selected)
    return document, cases


def workload(name, dimension, factor):
    if name in {"accounting", "accounting-single"}:
        test = ("test_qualification" if name == "accounting" else
                "test_qualification.ObservationContractTests.test_unchanged_contract_accepts_applicable_fresh_evidence")
        stream = io.StringIO()
        result = unittest.TextTestRunner(stream=stream, verbosity=0).run(unittest.defaultTestLoader.loadTestsFromName(test))
        return {"tests": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
                "skipped": len(result.skipped), "test_log": stream.getvalue()}

    import qualification as q
    import qualification_evidence as evidence

    cases, metadata = evidence.load_cases("HEAD") if name == "history" else evidence.load_catalog()
    document, baseline = q.read_json(q.ASSOCIATIONS), q.read_json(q.BASELINE)
    if dimension:
        document, cases = scaled(document, cases, dimension, factor)
        baseline = {"schema_version": 2, "required_forms": q.contract_projection(document), "changes": [],
                    "observation_contracts": q.observation_projection(document), "observation_changes": []}
    report = q.evaluate(document, cases, evidence.CONFIGURATIONS, baseline)
    raw = json.dumps(report, sort_keys=True, separators=(",", ":")).encode()
    return {"claims": len(document["forms"]), "obligations": sum(len(row["obligations"]) for row in document["forms"]),
            "retained_contracts": len(document["observation_contracts"]), "report_bytes": len(raw),
            "report_sha256": digest(raw), "incomplete_evidence": metadata.get("incomplete", False),
            "statuses": dict(Counter(row["status"] for row in report["forms"]))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=ROOT)
    parser.add_argument("--workload", choices=("accounting", "accounting-single", "structural", "history"), required=True)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--scale-dimension", choices=("claims", "contracts", "observations"))
    parser.add_argument("--scale", type=int, default=1)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.repeat <= 10 or not 1 <= args.scale <= 64:
        parser.error("repeat must be 1..10 and synthetic scale 1..64")
    if args.scale_dimension and args.workload != "structural":
        parser.error("synthetic growth is structural-only")
    root = args.repository.resolve()
    sys.path.insert(0, str(root / "tests/differential"))
    before = identity(root)
    counters = {"active": False, "opens": 0, "paths": set(), "subprocesses": 0, "git": Counter()}

    def audit(event, arguments):
        if not counters["active"]:
            return
        if event == "open" and isinstance(arguments[0], (str, bytes)):
            counters["opens"] += 1
            counters["paths"].add(str(arguments[0]))
        elif event == "subprocess.Popen":
            counters["subprocesses"] += 1
            command = arguments[1]
            if command and Path(str(command[0])).name == "git":
                index = 1
                while index < len(command) and command[index] in {"-C", "-c"}:
                    index += 2
                counters["git"][str(command[index]) if index < len(command) else "unknown"] += 1

    sys.addaudithook(audit)
    samples = []
    for index in range(args.repeat):
        counters.update(active=True, opens=0, paths=set(), subprocesses=0, git=Counter())
        profiler = cProfile.Profile()
        started = time.perf_counter()
        if args.profile:
            profiler.enable()
        result = workload(args.workload, args.scale_dimension, args.scale)
        if args.profile:
            profiler.disable()
        elapsed = time.perf_counter() - started
        counters["active"] = False
        sample = {"index": index, "duration_seconds": elapsed, "result": result,
                  "python_file_opens": counters["opens"], "distinct_python_opened_paths": len(counters["paths"]),
                  "subprocesses": counters["subprocesses"], "git_operations": dict(counters["git"]),
                  "peak_process_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  "peak_reaped_child_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}
        if args.profile:
            functions = []
            for entry in profiler.getstats():
                code = entry.code
                name = code if isinstance(code, str) else f"{code.co_filename}:{code.co_firstlineno}:{code.co_name}"
                functions.append({"function": name, "calls": entry.callcount,
                                  "cumulative_seconds": entry.totaltime, "self_seconds": entry.inlinetime})
            sample["profile"] = sorted(functions, key=lambda row: row["cumulative_seconds"], reverse=True)[:60]
            sample["identity_operations"] = [row for row in functions if any(
                row["function"].endswith(":" + name) for name in
                ("owner_identities", "owner_identities_many", "sha256", "digest", "compare", "read_many",
                 "read", "object_id", "load_catalog", "case_definitions"))]
        samples.append(sample)
        print(json.dumps({"sample": index, "seconds": elapsed, "workload": args.workload}), flush=True)
    after = identity(root)
    value = {"schema": "forge.cpu3f-accounting-measurement.v1", "synthetic_only": bool(args.scale_dimension),
             "scope": "Validation cost only; no semantic qualification or CI performance gate.",
             "host": {"platform": platform.platform(), "machine": platform.machine(), "python": sys.version,
                      "logical_cpus": os.cpu_count(), "git": subprocess.check_output(["git", "--version"], text=True).strip()},
             "workload": args.workload, "profiled": args.profile, "repeat_in_one_process": args.repeat,
             "source_before": before, "source_after": after, "sources_unchanged_during_run": before["sources"] == after["sources"],
             "measurement_script_sha256": digest(Path(__file__).read_bytes()),
             "scale_dimension": args.scale_dimension, "scale": args.scale, "samples": samples,
             "limits": ["File opens count Python audit events, not kernel reads made by Git or shared libraries.",
                        "Maximum RSS is process-lifetime high water, not per-operation allocation or aggregate process-tree RSS.",
                        "Independent commands include cold Python imports, not a flushed OS filesystem cache.",
                        "cProfile and audit hooks add overhead; compare like instrumentation only."]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    return 0 if all(not sample["result"].get("failures") and not sample["result"].get("errors") for sample in samples) else 1


if __name__ == "__main__":
    sys.exit(main())
