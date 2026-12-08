#!/usr/bin/env python3
"""Validate the retained CI.4 incident, scan and reproduction evidence.

  python3 -B <this-file> [--directory DIR]

Checks that every recorded count is derivable from the retained files: the CI
scan's totals from its stall list and tables, each Windows incident occurrence
from the scan, each reproduction arm's counts from its retained summary or suite
log, and the runner-minute total from its jobs and against the recorded budget.

It also checks the CI.4a preservation records: artifacts.json covers every cited
run and job, each preserved file matches its digest and the archive manifest,
and every non-preserved entry says why; corrections.json quotes each corrected
statement exactly, the historical ledgers still hold it unchanged, the research
document no longer does and links the corrections, and a verified-later claim
is recomputed from its archived records. A below-capture-parent attribution
needs cited evidence. Lifecycle records and summaries must be a readable v1 or v2.

It reads this directory, the research document beside it and, for cited
sources, the repository, and executes nothing. Exit status: 0 passed,
1 contradictory or malformed evidence.
"""
import hashlib
import argparse
import collections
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
ARTIFACT_STATUS = {"preserved", "metadata-only", "excluded", "unavailable"}
CORRECTION_KINDS = {"overstated", "unsupported-inference", "contradicted", "verified-later", "superseded",
                    "additional-observation"}
ATTRIBUTIONS = {"capture-parent", "below-capture-parent", "unresolved"}
LIFECYCLE_FIELDS = {
    "forge.reference-lifecycle.v1": {"phase", "observations", "cleanup", "process_terminated", "timeout_seconds"},
    "forge.reference-lifecycle.v2": {"phase", "observations", "cleanup", "process_terminated", "timeout_seconds",
                                     "outcome", "failure_kinds", "termination"},
}
# Per-label launch counts: v1 counted outcomes, v2 classifications.
SUMMARY_COUNTS = {"forge.reference-reliability-run.v1": "outcomes", "forge.reference-reliability-run.v2": "classifications"}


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
    counts = summary_counts(summary, label)
    require(counts == summary["launches"], f"{label}: summary outcomes do not add up")
    # Only a failed launch retains a lifecycle record, and the baseline launcher retains none.
    records = sorted(folder.rglob("*.lifecycle.json"))
    require(len(records) <= summary["failures"], f"{label}: more lifecycle records than failed launches")


def summary_counts(summary, label):
    """Launches counted per label, read by the summary's own schema version."""
    field = SUMMARY_COUNTS.get(summary.get("schema", "forge.reference-reliability-run.v1"))
    require(field is not None, f"{label}: unreadable summary schema {summary.get('schema')!r}")
    return sum(sum(row[field].values()) for row in summary["labels"].values())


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


def digest(data):
    return hashlib.sha256(data).hexdigest()


def contained(directory, relative, label):
    path = (directory / relative).resolve()
    require(path.is_relative_to(directory.resolve()) and path.is_file(), f"{label}: {relative} is missing")
    return path


def check_archive(directory, inventory):
    """The archive manifest lists exactly the archive's files, with their digests."""
    root = directory / "archive"
    manifest = (root / "SHA256SUMS").read_bytes()
    require(digest(manifest) == inventory["archive_manifest_sha256"], "artifacts: archive manifest digest differs")
    listed = {}
    for line in manifest.decode("utf-8").splitlines():
        checksum, _, name = line.partition("  ")
        require(DIGEST.fullmatch(checksum) and name not in listed, f"archive manifest: malformed line {line!r}")
        listed[name] = checksum
    present = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()} - {"SHA256SUMS"}
    require(present == set(listed), f"archive: unlisted or missing files {sorted(present ^ set(listed))}")
    for name, checksum in listed.items():
        require(digest((root / name).read_bytes()) == checksum, f"archive: {name} differs from its digest")


def cited(ledger, document):
    runs = collections.defaultdict(set)
    for incident in ledger["incidents"]:
        for occurrence in incident["occurrences"] + incident.get("related", []):
            runs[occurrence["run_id"]].add(occurrence["job_id"])
    for run in document["runs"]:
        runs[run["run_id"]].update(job["job_id"] for job in run["jobs"])
        if run.get("source_run"):
            runs.setdefault(run["source_run"], set())
    return runs


def check_inventory(directory, inventory, ledger, document):
    check_archive(directory, inventory)
    runs = {run["run_id"]: run for run in inventory["runs"]}
    preserved_manifests = set()
    for run_id, jobs in cited(ledger, document).items():
        require(run_id in runs, f"artifacts: cited run {run_id} has no inventory entry")
        logged = {job["job_id"]: job for job in runs[run_id]["jobs"]}
        for job in jobs:
            require(job in logged, f"artifacts: cited job {job} of run {run_id} has no log entry")
    for run in inventory["runs"]:
        label = f"artifacts: run {run['run_id']}"
        for artifact in run["artifacts"]:
            name = f"{label} artifact {artifact['id']}"
            require(artifact["status"] in ARTIFACT_STATUS, f"{name}: invalid status")
            require(re.fullmatch(r"sha256:[0-9a-f]{64}", artifact["api_digest"]), f"{name}: invalid API digest")
            require(artifact["status"] == "preserved" or artifact.get("reason"), f"{name}: needs a reason")
            for member in artifact.get("preserved", []):
                path = contained(directory, member["location"], name)
                require(digest(path.read_bytes()) == member["sha256"], f"{name}: {member['location']} differs")
                if member["path"] == "SHA256SUMS":
                    preserved_manifests.add(member["sha256"])
        for job in run["jobs"]:
            name = f"{label} job {job['job_id']}"
            if job["status"] == "excerpt":
                require(DIGEST.fullmatch(job["sha256"]) and job["size"] > 0, f"{name}: invalid log identity")
                contained(directory, job["excerpt"], name)
            else:
                require(job["status"] == "unavailable" and job.get("reason"), f"{name}: needs a reason")
    require(ledger["inputs"]["executable_manifest_sha256"] in preserved_manifests,
            "artifacts: the ledger's shared executable manifest is not preserved")
    for incident in ledger["incidents"]:
        for occurrence in incident["occurrences"] + incident.get("related", []):
            manifest = occurrence["executable_manifest_sha256"]
            artifacts = runs[occurrence["run_id"]]["artifacts"]
            inputs = [row for row in artifacts if row["name"] == "executable-reference-inputs"]
            if manifest and any(row["status"] == "preserved" for row in inputs):
                require(manifest in preserved_manifests,
                        f"{incident['id']}: manifest {manifest[:12]} differs from the preserved SHA256SUMS")


def pointer(document, path):
    value = document
    for part in path.strip("/").split("/"):
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def recompute(directory, derivation):
    """Recount completed launches and their statuses from archived launch records."""
    completed = other = 0
    # C7 keys statuses by crt-stream case; a whole-label derivation keys them by label.
    keyed = (lambda label: label) if derivation.get("key") == "label" else (lambda label: label.split("-")[1])
    for relative in derivation["records"]:
        path = contained(directory, relative, "derivation")
        if path.name == "launches.reduced.json":
            reduced = json.loads(path.read_text(encoding="utf-8"))
            for row in reduced["completed"]:
                require(row["status"] == derivation["expected_status"][keyed(row["label"])],
                        f"derivation: {row['label']} status {row['status']:#x} is not the pinned one")
                completed += row["launches"]
            other += len(reduced["not_completed"])
            continue
        if path.name == "rounds.json":
            lines = [line for row in json.loads(path.read_text(encoding="utf-8"))["rounds"]
                     for line in row.get("launches.jsonl", "").splitlines()]
        else:
            lines = path.read_text(encoding="utf-8").splitlines()
        for record in map(json.loads, lines):
            if record.get("outcome", record.get("classification")) not in ("completed", "expected-completion"):
                other += 1
                continue
            require(record["status"] == derivation["expected_status"][keyed(record["label"])],
                    f"derivation: {record['label']} status {record['status']:#x} is not the pinned one")
            completed += 1
    require((completed, other) == (derivation["completed"], derivation["not_completed"]),
            f"derivation: recomputed {completed} completed and {other} other launches")


def check_corrections(directory, corrections, repository):
    narrative = directory / "../reference-process-reliability.md"
    seen = set()
    for row in corrections["corrections"]:
        name = row["id"]
        require(name not in seen, f"duplicate correction {name}")
        seen.add(name)
        require(row["kind"] in CORRECTION_KINDS, f"{name}: invalid kind")
        require(row["correction"] and row["evidence"], f"{name}: needs a correction and evidence")
        for field in ("revision", "removed_in"):
            require(field == "removed_in" and field not in row or row.get(field) in corrections["revisions"],
                    f"{name}: {field} is not a recorded revision")
        target = row["target"]
        if "pointer" in target:
            value = pointer(json.loads(contained(directory, target["path"], name).read_text(encoding="utf-8")),
                            target["pointer"])
            # Historical records are never rewritten: the corrected statement must remain.
            require(row["original"] is None or row["original"] in value,
                    f"{name}: the historical record no longer holds the corrected statement")
        else:
            require((directory / target["path"]).resolve() == narrative.resolve(), f"{name}: unknown target")
            text = narrative.read_text(encoding="utf-8")
            require(row["original"] and row["original"] not in text, f"{name}: the narrative still states the original")
            require("reference-process-reliability/corrections.json" in text,
                    f"{name}: the narrative does not link its corrections")
        for evidence in row["evidence"]:
            if evidence.startswith("repository:"):
                require((repository / evidence.removeprefix("repository:")).exists(), f"{name}: {evidence} is missing")
            else:
                require((directory / evidence).exists(), f"{name}: {evidence} is missing")
        if row["kind"] == "verified-later":
            require(row.get("derivation"), f"{name}: a later verification needs its derivation")
        if row.get("derivation"):
            recompute(directory, row["derivation"])


def check_attributions(directory, ledger):
    for incident in ledger["incidents"]:
        attribution = incident.get("attribution")
        if attribution is None:
            continue
        require(attribution in ATTRIBUTIONS, f"{incident['id']}: invalid attribution")
        if attribution == "below-capture-parent":
            # Absence of a capture-parent report is not positive evidence.
            cited_files = incident.get("attribution_evidence", [])
            require(cited_files, f"{incident['id']}: a below-capture-parent attribution needs positive evidence")
            for relative in cited_files:
                contained(directory, relative, incident["id"])


def check_lifecycle_records(directory):
    for path in sorted(directory.rglob("*.lifecycle.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        fields = LIFECYCLE_FIELDS.get(record.get("schema"))
        require(fields is not None, f"{path.name}: unreadable lifecycle schema {record.get('schema')!r}")
        require(fields <= record.keys(), f"{path.name}: missing {sorted(fields - record.keys())}")


def validate(directory, repository):
    stalls = check_scan(load(directory, "ci-scan.json", "forge.ci-job-scan.v1"))
    document = load(directory, "reproductions.json", "forge.reference-process-reproductions.v1")
    measured = check_reproductions(directory, document)
    ledger = load(directory, "incidents.json", "forge.reference-process-incidents.v1")
    check_incidents(ledger, stalls, measured)
    check_attributions(directory, ledger)
    check_lifecycle_records(directory)
    check_inventory(directory, load(directory, "artifacts.json", "forge.reference-process-artifact-inventory.v1"),
                    ledger, document)
    check_corrections(directory, load(directory, "corrections.json", "forge.reference-process-corrections.v1"),
                      repository)


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--directory", type=Path, default=HERE)
    parser.add_argument("--repository", type=Path, default=HERE.parents[2])
    options = parser.parse_args(arguments)
    try:
        validate(options.directory, options.repository)
    except (Invalid, KeyError, TypeError, ValueError, OSError) as error:
        print(f"invalid CI.4 evidence: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    print("CI.4 evidence: passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
