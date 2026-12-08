"""Validate the retained CI.4c entry-lifecycle evidence (docs/research/entry-lifecycle-semantics.md).

The validator only reads files. It recomputes every finding count from the retained observation
reports, binds each launch to the recorded fixture digests, keeps native Windows observations
(authoritative) apart from Wine observations (comparative), checks archive integrity and enforces
the agreed runner-minute budget.

Usage: validate_evidence.py [EVIDENCE-DIRECTORY]
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
RUNS_SCHEMA = "forge.entry-lifecycle-runs.v1"
FINDINGS_SCHEMA = "forge.entry-lifecycle-findings.v1"
FIXTURES_SCHEMA = "forge.entry-lifecycle-fixture-digests.v1"
REPORT_SCHEMA = "forge.entry-lifecycle-run.v1"
AUTHORITY = {"windows": "authoritative", "wine": "comparative"}


class EvidenceError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise EvidenceError(message)


def load(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as error:
        raise EvidenceError(f"{path.name}: unreadable: {error}") from error


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_archive(root):
    """Every retained file except SHA256SUMS itself is listed with its digest, and nothing else is."""
    sums = root / "SHA256SUMS"
    require(sums.is_file(), "SHA256SUMS is missing")
    listed = {}
    for line in sums.read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        listed[name] = digest
    retained = {path.relative_to(root).as_posix() for path in root.rglob("*")
                if path.is_file() and path.name != "SHA256SUMS" and "__pycache__" not in path.parts
                and path.suffix != ".py"}
    require(set(listed) == retained, f"SHA256SUMS lists {sorted(set(listed) ^ retained)} inconsistently")
    for name, digest in listed.items():
        require(sha256(root / name) == digest, f"{name}: digest differs from SHA256SUMS")


def count(launches):
    """The comparable finding for one fixture in one environment and arm."""
    return {"launches": len(launches),
            "outcomes": dict(sorted(Counter(row["observation"]["outcome"] or "none" for row in launches).items())),
            "process_exits": sorted({row["observation"]["process_exit"] for row in launches
                                     if row["observation"]["process_exit"] is not None}),
            "hypothesis_mismatches": sum(bool(row["hypothesis_mismatches"]) for row in launches),
            "observer_failures": sum(row["observation"]["observer_exit"] != 0 for row in launches)}


def validate(root=HERE):
    root = Path(root)
    check_archive(root)
    fixtures = load(root / "fixtures.json")
    require(fixtures.get("schema") == FIXTURES_SCHEMA, "fixtures.json: unexpected schema")
    digests = fixtures["sha256"]
    require(all(name.startswith("lifecycle-") for name in digests), "fixtures.json records a non-lifecycle image")
    runs = load(root / "runs.json")
    require(runs.get("schema") == RUNS_SCHEMA, "runs.json: unexpected schema")
    budget = runs["budget_runner_minutes"]
    used = round(sum(job["runner_minutes"] for run in runs["runs"] for job in run["jobs"]), 2)
    require(used == runs["used_runner_minutes"], f"runs.json records {runs['used_runner_minutes']} minutes, jobs sum {used}")
    require(used <= budget, f"runner use {used} exceeds the {budget}-minute budget")

    reports = {}
    for run in runs["runs"]:
        for name in run["reports"]:
            require(name not in reports, f"{name} is listed twice")
            report = load(root / name)
            require(report.get("schema") == REPORT_SCHEMA, f"{name}: unexpected report schema")
            environment = report["environment"]
            require(report["authority"] == AUTHORITY[environment], f"{name}: {environment} must be {AUTHORITY[environment]}")
            require(Path(name).stem == f"{environment}-{report['arm']}", f"{name}: file name differs from its environment and arm")
            require(str(report["run"]["GITHUB_RUN_ID"]) == str(run["run_id"]), f"{name}: belongs to another run")
            require(report["inputs_sha256sums"] == fixtures["sha256sums"],
                    f"{name}: observed inputs other than the recorded producer package")
            require(digests.get(report["observer"]["name"]) == report["observer"]["sha256"],
                    f"{name}: the observer is not the recorded observer")
            for launch in report["launches"]:
                if launch["identity"] == "producer-sha256sums":
                    require(digests.get(launch["name"]) == launch["sha256"],
                            f"{name}/{launch['label']}: {launch['name']} is not the recorded fixture")
            reports[name] = report
    listed = {path.relative_to(root).as_posix() for path in (root / "observations").rglob("*.json")} \
        if (root / "observations").is_dir() else set()
    require(listed <= set(reports) | {name for run in runs["runs"] for name in run.get("host", [])},
            f"unlisted observation files: {sorted(listed - set(reports))}")

    findings = load(root / "findings.json")
    require(findings.get("schema") == FINDINGS_SCHEMA, "findings.json: unexpected schema")
    recomputed = {}
    for report in reports.values():
        key = f"{report['environment']}-{report['arm']}"
        grouped = {}
        for launch in report["launches"]:
            grouped.setdefault(launch["id"], []).append(launch)
        for fixture, launches in grouped.items():
            target = recomputed.setdefault(fixture, {}).setdefault(key, [])
            target.extend(launches)
    recomputed = {fixture: {key: count(launches) for key, launches in sorted(arms.items())}
                  for fixture, arms in sorted(recomputed.items())}
    recorded = {fixture: {key: {field: value for field, value in row.items() if field != "conclusion"}
                          for key, row in arms.items()}
                for fixture, arms in findings["fixtures"].items()}
    require(recorded == recomputed, "findings.json differs from the counts recomputed from the observations")
    for fixture, arms in findings["fixtures"].items():
        for key, row in arms.items():
            if key.startswith("wine-"):
                require("wine" in row.get("conclusion", "").lower() or not row.get("conclusion"),
                        f"{fixture}/{key}: a Wine conclusion must name Wine as its source")
    return {"runs": len(runs["runs"]), "reports": len(reports), "runner_minutes": used,
            "fixtures_observed": len(recomputed)}


def main(argv):
    try:
        summary = validate(Path(argv[1]) if len(argv) > 1 else HERE)
    except EvidenceError as error:
        print(f"entry-lifecycle evidence invalid: {error}", file=sys.stderr)
        return 1
    print("entry-lifecycle evidence valid: " + ", ".join(f"{key}={value}" for key, value in summary.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
