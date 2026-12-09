"""Opt-in CPU.3f accounting measurements; never supplies semantic evidence."""

import argparse
from collections import Counter
import copy
import cProfile
import hashlib
import io
import json
from pathlib import Path
import platform
import pstats
import resource
import subprocess
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]


def inventory():
    import qualification as q

    document = q.read_json(q.ASSOCIATIONS)
    active = {row["observation_contract"] for form in document["forms"]
              for row in form["associations"] if "observation_contract" in row}
    paths = [q.ASSOCIATIONS, q.BASELINE, ROOT / "tests/differential/qualification.py",
             ROOT / "tests/differential/qualification_observations.py",
             ROOT / "tests/differential/test_qualification.py",
             ROOT / "docs/research/evidence_revisions.py"]
    return {"claims": len(document["forms"]),
            "obligations": sum(len(row["obligations"]) for row in document["forms"]),
            "retained_contracts": len(document["observation_contracts"]),
            "active_contracts": len(active),
            "source_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                              for path in paths}}


def workload(name):
    if name == "synthetic":
        return synthetic_scaling()
    if name == "suite":
        import test_qualification

        suite = unittest.defaultTestLoader.loadTestsFromModule(test_qualification)
        result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
        if not result.wasSuccessful():
            raise RuntimeError(str(result.errors + result.failures))
        return {"tests": result.testsRun, "skipped": len(result.skipped)}
    import qualification as q
    import qualification_evidence as evidence

    cases, metadata = (evidence.load_catalog() if name == "structural" else evidence.load_cases("HEAD"))
    report = q.evaluate(q.read_json(q.ASSOCIATIONS), cases, evidence.CONFIGURATIONS, q.read_json(q.BASELINE))
    return {"report_bytes": len(json.dumps(report).encode()), "incomplete": metadata.get("incomplete", False),
            "report_sha256": q.digest(report)}


def synthetic_scaling():
    """Grow test-only inventories without writing the authoritative registry."""
    import qualification as q
    import qualification_evidence as evidence
    from test_qualification import CONFIGURATIONS, baseline, case, contract, obligation

    samples = []

    def measure(axis, size, document, cases, configurations):
        reviewed = baseline(document)
        started = time.perf_counter()
        report = q.evaluate(document, cases, configurations, reviewed)
        duration = time.perf_counter() - started
        samples.append({"synthetic": True, "axis": axis, "size": size,
                        "duration_seconds": duration, "report_bytes": len(json.dumps(report).encode()),
                        "claims": len(document["forms"]),
                        "obligations": sum(len(row["obligations"]) for row in document["forms"]),
                        "retained_contracts": len(document.get("observation_contracts", []))})

    for count in (1, 16, 64, 256):
        document = contract()
        template = document["forms"].pop()
        for index in range(count):
            form = copy.deepcopy(template)
            form["id"] += f".{index}"
            form["identity"]["context"] += f"; synthetic form {index}"
            for row in form["obligations"]:
                row["id"] += f".{index}"
            form["associations"][0]["obligations"] = [row["id"] for row in form["obligations"]]
            document["forms"].append(form)
        measure("active-claims", count, document, {"test/case": case()}, CONFIGURATIONS)

    for count in (2, 16, 64, 256):
        document = contract()
        names = [f"synthetic-observation-{index}" for index in range(count)]
        document["forms"][0]["obligations"] = [obligation(name, name) for name in names]
        document["forms"][0]["associations"][0]["obligations"] = names
        measure("observations", count, document, {"test/case": case(names)}, CONFIGURATIONS)

    original = q.read_json(q.ASSOCIATIONS)
    cases, _ = evidence.load_catalog()
    for multiplier in (1, 2, 4, 8):
        document = copy.deepcopy(original)
        for index in range(1, multiplier):
            for row in original["observation_contracts"]:
                retained = copy.deepcopy(row)
                retained["id"] += f".synthetic-history-{index}"
                document["observation_contracts"].append(retained)
        measure("retained-historical-contracts", len(document["observation_contracts"]),
                document, cases, evidence.CONFIGURATIONS)
    return {"synthetic": True, "semantic_evidence": False, "scaling_samples": samples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workload", choices=("suite", "structural", "historical", "synthetic"), default="suite")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not 1 <= args.repeat <= 20:
        parser.error("repeat must be between 1 and 20")
    result = {"schema": "forge.cpu3f.accounting-profile.v1", "semantic_evidence": False,
              "workload": args.workload, "profiled": args.profile,
              "environment": {"platform": platform.platform(), "python": sys.version,
                              "git": subprocess.check_output(["git", "--version"], text=True).strip()},
              "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "working_tree": subprocess.check_output(["git", "status", "--porcelain=v1"], cwd=ROOT, text=True),
              "inventory": inventory(), "samples": []}
    counts = Counter()
    commands = Counter()
    paths = Counter()

    def audit(event, values):
        if event == "subprocess.Popen":
            counts["subprocesses"] += 1
            command = values[1]
            # Paths/revision values vary; preserve command family accounting.
            commands[" ".join(str(item) for item in command[:2])] += 1
        elif event == "open":
            counts["open_operations"] += 1
            if isinstance(values[0], (str, bytes)):
                paths[str(values[0])] += 1

    sys.addaudithook(audit)
    original_sha256 = hashlib.sha256

    def measured_sha256(raw=b"", *positional, **keywords):
        counts["sha256_constructions"] += 1
        counts["sha256_constructor_input_bytes"] += len(raw)
        return original_sha256(raw, *positional, **keywords)

    hashlib.sha256 = measured_sha256
    for index in range(args.repeat):
        counts.clear()
        commands.clear()
        paths.clear()
        profile = cProfile.Profile() if args.profile else None
        if profile:
            profile.enable()
        started = time.perf_counter()
        outcome = workload(args.workload)
        duration = time.perf_counter() - started
        if profile:
            profile.disable()
        usage = resource.getrusage(resource.RUSAGE_SELF)
        peak_rss_kib = usage.ru_maxrss // 1024 if sys.platform == "darwin" else usage.ru_maxrss
        sample = {"index": index, "process_phase": "first-in-process" if not index else "repeat-in-process",
                  "duration_seconds": duration, "peak_rss_kib_process_high_water": peak_rss_kib,
                  "outcome": outcome, "operations": dict(counts), "subprocess_commands": dict(commands),
                  "distinct_opened_paths": len(paths), "top_opened_paths": paths.most_common(12)}
        if profile:
            output = io.StringIO()
            pstats.Stats(profile, stream=output).strip_dirs().sort_stats("cumulative").print_stats(35)
            sample["profile_cumulative"] = output.getvalue()
        result["samples"].append(sample)
        print(f"{args.workload} sample {index}: {duration:.3f}s", flush=True)
    hashlib.sha256 = original_sha256
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
