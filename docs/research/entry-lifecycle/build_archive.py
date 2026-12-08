"""Import downloaded entry-lifecycle research artifacts into the retained evidence archive.

Every experiment directory found beneath the given artifact directories (one holding an
experiment.json) is first re-derived at its recorded research revision, exactly as
validate_evidence.py does; any problem rejects the whole import before anything is written.
An experiment already retained with identical bytes is a no-op; one with the same id and other
content is a conflict and is rejected. Nothing retained is ever overwritten or removed, and
failed or incomplete experiments are retained like complete ones.

The import appends each new experiment to its run attempt in runs.json (creating the row with
no jobs; the reviewer records jobs and runner minutes), then recomputes producers.json,
findings.json and SHA256SUMS. It never writes interpretations or corrections.

Usage: build_archive.py [--directory DIR] [--history REPOSITORY] ARTIFACT-DIRECTORY...
"""
import argparse
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_evidence as evidence  # noqa: E402
from validate_evidence import History, MissingEvidence, require  # noqa: E402


def write(path, document):
    path.write_bytes(evidence.canonical(document))


def same_tree(left, right):
    files = evidence.retained_files
    return files(left) == files(right) and all((left / name).read_bytes() == (right / name).read_bytes()
                                               for name in files(left))


def incoming(artifacts):
    found = {}
    for artifact in artifacts:
        for path in sorted(Path(artifact).rglob("experiment.json")):
            name = path.parent.name
            require(name not in found or same_tree(found[name], path.parent),
                    f"{name} appears twice among the artifacts with different content")
            found[name] = path.parent
    return found


def import_artifacts(root, history, artifacts):
    root = Path(root)
    archive = evidence.Archive(root, history)
    retained = archive.experiments()
    runs = evidence.load(root / "runs.json", evidence.RUNS_SCHEMA)
    found, new = incoming(artifacts), {}
    for name, source in found.items():
        target = root / "experiments" / name
        if target.exists():
            require(same_tree(source, target), f"{name} is already retained with other content; nothing imported")
            continue
        new[name] = (archive.check_experiment(source), json.loads((source / "report.json").read_text()))
    # Conflicting producer identities are rejected before anything is written.
    combined = {**retained, **new}
    evidence.producers(combined)

    for name, (experiment, _) in sorted(new.items()):
        shutil.copytree(found[name], root / "experiments" / name)
        key = (experiment["run"]["run_id"], experiment["run"]["run_attempt"])
        row = next((run for run in runs["runs"] if (str(run["run_id"]), str(run["attempt"])) == key), None)
        if row is None:
            row = {"run_id": key[0], "attempt": key[1], "research_commit": experiment["research"]["commit"],
                   "producer_run": experiment["producer"]["run_id"], "jobs": [], "experiments": []}
            runs["runs"].append(row)
        row["experiments"] = sorted({*row["experiments"], name})
    runs["runs"].sort(key=lambda run: (int(run["run_id"]), int(run["attempt"])))
    write(root / "runs.json", runs)
    write(root / "producers.json", evidence.producers(combined))
    write(root / "findings.json", evidence.findings(combined, evidence.verdict_function()))
    (root / "SHA256SUMS").write_text(evidence.sums_text(root))
    return sorted(new)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("artifacts", type=Path, nargs="+")
    parser.add_argument("--directory", type=Path, default=HERE)
    parser.add_argument("--history", type=Path, default=HERE.parents[2])
    args = parser.parse_args(argv)
    try:
        imported = import_artifacts(args.directory, History(args.history), args.artifacts)
        summary = evidence.validate(args.directory, History(args.history))
    except MissingEvidence as error:
        print(f"entry-lifecycle import incomplete: {error}", file=sys.stderr)
        return 2
    except (ValueError, KeyError, TypeError) as error:
        print(f"entry-lifecycle import rejected: {error}", file=sys.stderr)
        return 1
    print(f"imported {imported or 'nothing new'}; archive valid: {json.dumps(summary, sort_keys=True)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
