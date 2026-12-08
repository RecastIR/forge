"""Retain downloaded entry-lifecycle research artifacts as repository evidence.

Copies each driver report into observations/<environment>/<run>-a<attempt>/, records the producer
fixture digests, recomputes the finding counts (keeping reviewed conclusions) and rewrites
SHA256SUMS. Ledger rows in runs.json (jobs, minutes, host) are written by the reviewer; this script
only appends the report names to the matching run.

Usage: build_archive.py PRODUCER-SHA256SUMS PRODUCER-JSON ARTIFACT-DIRECTORY...
"""
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_evidence  # noqa: E402


def write(path, document):
    path.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n")


def main(argv):
    sums, producer, artifacts = Path(argv[1]), json.loads(Path(argv[2]).read_text()), [Path(arg) for arg in argv[3:]]
    fixtures = {"schema": validate_evidence.FIXTURES_SCHEMA, "producer": producer,
                "sha256sums": validate_evidence.sha256(sums),
                "sha256": dict(sorted((name, digest) for digest, name in
                                      (line.split(maxsplit=1) for line in sums.read_text().splitlines())))}
    write(HERE / "fixtures.json", fixtures)

    runs = json.loads((HERE / "runs.json").read_text())
    for artifact in artifacts:
        for report_path in sorted(artifact.glob("*.json")):
            report = json.loads(report_path.read_text())
            if report.get("schema") != validate_evidence.REPORT_SCHEMA:
                continue
            run_id, attempt = report["run"]["GITHUB_RUN_ID"], report["run"]["GITHUB_RUN_ATTEMPT"]
            relative = Path("observations", report["environment"], f"{run_id}-a{attempt}", report_path.name)
            (HERE / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(report_path, HERE / relative)
            run = next(row for row in runs["runs"] if str(row["run_id"]) == str(run_id))
            if relative.as_posix() not in run["reports"]:
                run["reports"].append(relative.as_posix())
    write(HERE / "runs.json", runs)

    findings = json.loads((HERE / "findings.json").read_text())
    grouped = {}
    for run in runs["runs"]:
        for name in run["reports"]:
            report = json.loads((HERE / name).read_text())
            for launch in report["launches"]:
                key = f"{report['environment']}-{report['arm']}"
                grouped.setdefault(launch["id"], {}).setdefault(key, []).append(launch)
    previous = findings["fixtures"]
    findings["fixtures"] = {
        fixture: {key: {**validate_evidence.count(launches),
                        **({"conclusion": previous[fixture][key]["conclusion"]}
                           if previous.get(fixture, {}).get(key, {}).get("conclusion") else {})}
                  for key, launches in sorted(arms.items())}
        for fixture, arms in sorted(grouped.items())}
    write(HERE / "findings.json", findings)

    retained = sorted(path.relative_to(HERE).as_posix() for path in HERE.rglob("*")
                      if path.is_file() and path.name != "SHA256SUMS" and path.suffix != ".py"
                      and "__pycache__" not in path.parts)
    (HERE / "SHA256SUMS").write_text("".join(f"{validate_evidence.sha256(HERE / name)}  {name}\n" for name in retained))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
