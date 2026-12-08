#!/usr/bin/env python3
"""Validate the retained CI.4 incident, scan and reproduction evidence.

  python3 -B <this-file> [--directory DIR]

Checks that every recorded count is derivable from the retained files: the CI
scan's totals from its stall list and tables, each Windows incident occurrence
from the scan, each reproduction arm's counts from its retained summary or suite
log, and the runner-minute total from its jobs and against the recorded budget.
It reads only this directory and executes nothing. Exit status: 0 passed,
1 contradictory or malformed evidence.
"""
import argparse
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
REVISION = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{64}")
REPRODUCTION = {"pending", "reproduced", "class-reproduced", "not-reproduced"}
ROOT_CAUSE = {"confirmed", "unresolved"}
SUITE_LINE = re.compile(r"repetition=(\d+) outcome=(success|failure) seconds=(\d+)")


class Invalid(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Invalid(message)


def load(directory, name, schema):
    document = json.loads((directory / name).read_text(encoding="utf-8"))
    require(document.get("schema") == schema, f"{name}: expected schema {schema}")
    return document


def check_scan(scan):
    stalls = scan["stalls"]
    require(scan["stall_jobs"] == len(stalls), "ci-scan: stall_jobs differs from the stall list")
    for table in ("by_runner_image", "by_day"):
        rows = scan[table].values()
        require(sum(row["jobs"] for row in rows) == scan["jobs"], f"ci-scan: {table} jobs differ from the total")
        require(sum(row["stall_jobs"] for row in rows) == len(stalls), f"ci-scan: {table} stalls differ from the list")
    keys = {(row["run_id"], row["attempt"], row["job_id"]) for row in stalls}
    require(len(keys) == len(stalls), "ci-scan: duplicate stall job")
    return keys


def check_incidents(ledger, stalls, measured):
    seen = set()
    for incident in ledger["incidents"]:
        name = incident["id"]
        require(name not in seen, f"duplicate incident {name}")
        seen.add(name)
        require(incident["reproduction"] in REPRODUCTION, f"{name}: invalid reproduction status")
        require(incident["root_cause"] in ROOT_CAUSE, f"{name}: invalid root-cause status")
        if incident["reproduction"] in {"reproduced", "class-reproduced"}:
            cited = incident.get("reproduction_evidence", {}).get("job_ids", [])
            require(cited and set(cited) <= measured, f"{name}: reproduction must cite measured reproduction jobs")
        if incident["root_cause"] == "confirmed":
            evidence = incident.get("root_cause_evidence") or {}
            require(evidence, f"{name}: a confirmed root cause needs its evidence")
            experiment = evidence.get("controlled_experiment", {}).get("job_ids", [])
            require(experiment and set(experiment) <= measured,
                    f"{name}: a confirmed root cause must cite a measured controlled experiment")
        require(incident["occurrences"], f"{name}: no occurrence")
        for occurrence in incident["occurrences"] + incident.get("related", []):
            require(REVISION.fullmatch(occurrence["head_sha"]), f"{name}: head_sha must be a full revision")
            manifest = occurrence["executable_manifest_sha256"]
            require(manifest is None or DIGEST.fullmatch(manifest), f"{name}: invalid manifest digest")
        if incident["backend"] == "windows-native":
            for occurrence in incident["occurrences"]:
                key = (occurrence["run_id"], occurrence["attempt"], occurrence["job_id"])
                require(key in stalls, f"{name}: occurrence {key} is not a scanned stall")


def suite_counts(path):
    lines = [SUITE_LINE.fullmatch(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    require(all(lines), f"{path.name}: malformed suite log")
    outcomes = [line.group(2) for line in lines]
    return len(outcomes), outcomes.count("failure")


def check_job(directory, run, job):
    label = f"run {run['run_id']} job {job['job_id']}"
    evidence = job.get("evidence")
    if job["outcome"] != "measured":
        require(evidence is None and "launches" not in job and "repetitions" not in job,
                f"{label}: an unmeasured job cannot carry measurements")
        return
    require(evidence, f"{label}: a measured job needs retained evidence")
    folder = directory / evidence
    require(folder.resolve().is_relative_to(directory.resolve()) and folder.is_dir(), f"{label}: missing evidence")
    if job["arm"] == "windows-suite":
        repetitions, failed = suite_counts(folder / "suite.txt")
        require((job["repetitions"], job["failed_repetitions"]) == (repetitions, failed),
                f"{label}: suite counts differ from suite.txt")
        # A failing stage stops its repetition, so it retains at most one lifecycle record.
        records = sorted(folder.rglob("*.lifecycle.json"))
        require(len(records) <= failed, f"{label}: more lifecycle records than failed repetitions")
        return
    summary = json.loads((folder / "isolated" / "summary.json").read_text(encoding="utf-8"))
    require(summary["arm"] == job["arm"], f"{label}: summary arm differs")
    require((job["launches"], job["failures"]) == (summary["launches"], summary["failures"]),
            f"{label}: launch counts differ from summary.json")
    outcomes = sum(sum(row["outcomes"].values()) for row in summary["labels"].values())
    require(outcomes == summary["launches"], f"{label}: summary outcomes do not add up")
    # Only a failed launch retains a lifecycle record, and the baseline launcher retains none.
    records = sorted(folder.rglob("*.lifecycle.json"))
    require(len(records) <= summary["failures"], f"{label}: more lifecycle records than failed launches")


def check_reproductions(directory, document):
    """Check every run and return the IDs of its measured jobs."""
    total, measured = 0.0, set()
    for run in document["runs"]:
        require(REVISION.fullmatch(run["head_sha"]), f"run {run['run_id']}: head_sha must be a full revision")
        manifest = run.get("executable_manifest_sha256")
        require(manifest is None or DIGEST.fullmatch(manifest), f"run {run['run_id']}: invalid manifest digest")
        minutes = round(sum(job["minutes"] for job in run["jobs"]), 2)
        require(minutes == run["runner_minutes"], f"run {run['run_id']}: runner_minutes differs from its jobs")
        total += minutes
        for job in run["jobs"]:
            check_job(directory, run, job)
            if job["outcome"] == "measured":
                measured.add(job["job_id"])
    total = round(total, 2)
    require(total == document["runner_minutes"], "reproductions: total runner_minutes differs from its runs")
    require(total <= document["budget_runner_minutes"], "reproductions: runner-minute budget exceeded")
    return measured


def validate(directory):
    stalls = check_scan(load(directory, "ci-scan.json", "forge.ci-job-scan.v1"))
    measured = check_reproductions(directory, load(directory, "reproductions.json",
                                                   "forge.reference-process-reproductions.v1"))
    check_incidents(load(directory, "incidents.json", "forge.reference-process-incidents.v1"), stalls, measured)


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--directory", type=Path, default=HERE)
    options = parser.parse_args(arguments)
    try:
        validate(options.directory)
    except (Invalid, KeyError, TypeError, ValueError, OSError) as error:
        print(f"invalid CI.4 evidence: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    print("CI.4 evidence: passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
