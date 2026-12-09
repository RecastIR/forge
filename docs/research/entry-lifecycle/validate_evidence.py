"""Validate the retained CI.4c entry-lifecycle evidence (docs/research/entry-lifecycle-semantics.md).

The archive keeps original evidence apart from interpretation:

    experiments/<run>-a<attempt>-<environment>-<arm>/   immutable, exactly as the driver wrote it
    producers.json        derived: each producer run and the identity its experiments admitted
    runs.json             ledger: research runs, attempts, jobs, runner minutes, experiments
    findings.json         derived: per-fixture results recomputed from the experiments
    interpretations.json  reviewed conclusions, citing experiments
    corrections.json      later corrections to interpretations; originals are never edited
    SHA256SUMS            every retained file except the scripts

Each experiment is re-derived with the driver, manifest and experiment sources read from Git at
its recorded research revision (evidence_revisions.History), never from the working tree. Every
raw launch is reparsed and reclassified; every stored derived field, count and digest must be
reproduced exactly. Windows experiments are authoritative and Wine experiments comparative.

Exit status: 0 valid; 1 contradictory evidence; 2 missing evidence or history.

Usage: validate_evidence.py [--directory DIR] [--history REPOSITORY]
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import types

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from evidence_revisions import History, MissingEvidence, require_commit  # noqa: E402

DRIVER_PATH = "tests/differential/reference/entry_lifecycle.py"
MANIFEST_PATH = "tests/differential/reference/entry-lifecycle/manifest.json"
RUNS_SCHEMA = "forge.entry-lifecycle-runs.v2"
PRODUCERS_SCHEMA = "forge.entry-lifecycle-producers.v1"
FINDINGS_SCHEMA = "forge.entry-lifecycle-findings.v2"
INTERPRETATIONS_SCHEMA = "forge.entry-lifecycle-interpretations.v1"
CORRECTIONS_SCHEMA = "forge.entry-lifecycle-corrections.v1"
LEDGERS = ("runs.json", "interpretations.json", "corrections.json")
DERIVED = ("producers.json", "findings.json")
AUTHORITY = {"windows": "authoritative", "wine": "comparative"}
REQUIRED_FILES = ("experiment.json", "host.json", "plan.json", "report.json", "INVENTORY",
                  "producer/identity.json", "producer/SHA256SUMS", "producer/admission.json")


class EvidenceError(ValueError):
    """The retained evidence contradicts itself or its recorded revisions."""


def require(condition, message):
    if not condition:
        raise EvidenceError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def canonical(document):
    return (json.dumps(document, indent=2, sort_keys=True) + "\n").encode()


def load(path, schema=None):
    if not path.is_file():
        raise MissingEvidence(f"missing {path.name}")
    try:
        document = json.loads(path.read_text())
    except ValueError as error:
        raise EvidenceError(f"{path.name}: unreadable: {error}") from error
    require(schema is None or document.get("schema") == schema, f"{path.name}: unexpected schema")
    return document


def retained_files(root):
    return sorted(path.relative_to(root).as_posix() for path in Path(root).rglob("*")
                  if path.is_file() and path.name != "SHA256SUMS" and path.suffix != ".py"
                  and "__pycache__" not in path.parts)


def sums_text(root):
    return "".join(f"{sha256((Path(root) / name).read_bytes())}  {name}\n" for name in retained_files(root))


class Revision:
    """The driver, manifest and experiment sources of one research revision, read from Git."""

    def __init__(self, history, commit):
        self.commit = history.commit(require_commit(commit, "research commit"))
        self.driver = types.ModuleType(f"entry_lifecycle_{self.commit}")
        # Only the driver's pure functions are used; none reads the working tree.
        self.driver.__dict__["__file__"] = str(HERE.parents[2] / DRIVER_PATH)
        exec(compile(history.read(self.commit, DRIVER_PATH), f"{self.commit}:{DRIVER_PATH}", "exec"),
             self.driver.__dict__)
        self.manifest = self.driver.load_manifest(text=history.read(self.commit, MANIFEST_PATH).decode())
        self.sources = {path: sha256(history.read(self.commit, path)) for path in self.driver.EXPERIMENT_SOURCES}


class Archive:
    def __init__(self, root, history):
        self.root = Path(root)
        self.history = history
        self.revisions = {}

    def revision(self, commit):
        if commit not in self.revisions:
            self.revisions[commit] = Revision(self.history, commit)
        return self.revisions[commit]

    def experiment_ids(self):
        directory = self.root / "experiments"
        return sorted(path.name for path in directory.iterdir() if path.is_dir()) if directory.is_dir() else []

    def check_experiment(self, directory):
        """Re-derive one experiment at its research revision; returns its experiment.json."""
        directory = Path(directory)
        if missing := [name for name in REQUIRED_FILES if not (directory / name).is_file()]:
            raise MissingEvidence(f"{directory.name}: missing {', '.join(missing)}")
        experiment = load(directory / "experiment.json")
        revision = self.revision(experiment.get("research", {}).get("commit"))
        problems = revision.driver.check_experiment(directory, revision.manifest, revision.sources)
        require(not problems, f"{directory.name}: " + "; ".join(problems))
        environment = experiment["environment"]
        require(experiment["authority"] == AUTHORITY[environment],
                f"{directory.name}: {environment} evidence must be {AUTHORITY[environment]}")
        return experiment

    def experiments(self):
        return {name: (self.check_experiment(self.root / "experiments" / name),
                       load(self.root / "experiments" / name / "report.json"))
                for name in self.experiment_ids()}


def producers(experiments):
    """producers.json: every producer run and the one identity its experiments admitted."""
    rows = {}
    for name, (experiment, _) in sorted(experiments.items()):
        producer = experiment["producer"]
        row = {key: producer[key] for key in ("identity_sha256", "head_commit", "sha256sums", "artifact_digest")}
        previous = rows.setdefault(producer["run_id"], row)
        require(previous == row, f"{name}: producer run {producer['run_id']} admitted with another identity")
    return {"schema": PRODUCERS_SCHEMA, "producers": dict(sorted(rows.items()))}


def findings(experiments, verdict):
    """findings.json: per fixture and <environment>-<arm>, results merged across experiments."""
    fixtures = {}
    for name, (experiment, report) in sorted(experiments.items()):
        key = f"{experiment['environment']}-{experiment['arm']}"
        for fixture, row in report["fixtures"].items():
            entry = fixtures.setdefault(fixture, {}).setdefault(key, {
                "authority": experiment["authority"], "experiments": [], "statuses": {}, "comparisons": {},
                "process_exits": [], "partial_experiments": []})
            entry["experiments"].append(name)
            if experiment["partial"]:
                entry["partial_experiments"].append(name)
            for field in ("statuses", "comparisons"):
                for value, count in row[field].items():
                    entry[field][value] = entry[field].get(value, 0) + count
            entry["process_exits"] = sorted(set(entry["process_exits"]) | set(row["process_exits"]))
    for arms in fixtures.values():
        for entry in arms.values():
            entry["statuses"] = dict(sorted(entry["statuses"].items()))
            entry["comparisons"] = dict(sorted(entry["comparisons"].items()))
            entry["verdict"] = verdict(entry["statuses"], entry["comparisons"])
    return {"schema": FINDINGS_SCHEMA, "fixtures": dict(sorted(fixtures.items()))}


def check_runs(runs, experiments):
    budget = runs["budget_runner_minutes"]
    used = round(sum(job["runner_minutes"] for run in runs["runs"] for job in run["jobs"]), 2)
    require(used == runs["used_runner_minutes"], f"runs.json records {runs['used_runner_minutes']} minutes, "
                                                 f"its jobs sum to {used}")
    require(used <= budget, f"runner use {used} exceeds the {budget}-minute budget")
    keys = [(str(run["run_id"]), str(run["attempt"])) for run in runs["runs"]]
    require(len(keys) == len(set(keys)), "runs.json lists a run attempt twice")
    listed = [name for run in runs["runs"] for name in run["experiments"]]
    require(len(listed) == len(set(listed)), "runs.json lists an experiment twice")
    require(sorted(listed) == sorted(experiments), f"runs.json and experiments/ differ: "
                                                   f"{sorted(set(listed) ^ set(experiments))}")
    for run in runs["runs"]:
        for name in run["experiments"]:
            experiment = experiments[name][0]
            require((experiment["run"]["run_id"], experiment["run"]["run_attempt"]) ==
                    (str(run["run_id"]), str(run["attempt"])), f"{name}: recorded under another run attempt")
            require(experiment["research"]["commit"] == run["research_commit"],
                    f"{name}: research commit differs from its run")
            require(experiment["producer"]["run_id"] == str(run["producer_run"]),
                    f"{name}: producer run differs from its run")
    return used


def check_interpretations(interpretations, corrections, experiments):
    ids = set()
    for row in interpretations["interpretations"]:
        require(row["id"] not in ids, f"interpretation {row['id']} is listed twice")
        ids.add(row["id"])
        require(row["experiments"], f"interpretation {row['id']} cites no experiment")
        for name in row["experiments"]:
            require(name in experiments, f"interpretation {row['id']} cites missing experiment {name}")
            report = experiments[name][1]
            require(row["fixture"] in report["fixtures"], f"interpretation {row['id']}: {name} has no {row['fixture']}")
        environments = {experiments[name][0]["environment"] for name in row["experiments"]}
        if row["authority"] == "authoritative":
            require(environments == {"windows"}, f"interpretation {row['id']} is authoritative but cites Wine")
        else:
            require(row["authority"] == "comparative", f"interpretation {row['id']}: unknown authority")
            require("wine" not in environments or "wine" in row["statement"].lower(),
                    f"interpretation {row['id']}: a Wine conclusion must name Wine as its source")
    for row in corrections["corrections"]:
        require(row["corrects"] in ids, f"correction {row['id']} corrects missing interpretation {row['corrects']}")
        require(row.get("reason") and row.get("statement"), f"correction {row['id']} needs a reason and a statement")


def validate(root=HERE, history=None):
    root = Path(root)
    history = history or History(HERE.parents[2])
    sums = root / "SHA256SUMS"
    if not sums.is_file():
        raise MissingEvidence("missing SHA256SUMS")
    require(sums.read_text() == sums_text(root), "SHA256SUMS differs from the retained files")
    runs = load(root / "runs.json", RUNS_SCHEMA)
    interpretations = load(root / "interpretations.json", INTERPRETATIONS_SCHEMA)
    corrections = load(root / "corrections.json", CORRECTIONS_SCHEMA)

    archive = Archive(root, history)
    experiments = archive.experiments()
    used = check_runs(runs, experiments)
    require(load(root / "producers.json", PRODUCERS_SCHEMA) == producers(experiments),
            "producers.json differs from the producers the experiments admitted")
    require(load(root / "findings.json", FINDINGS_SCHEMA) == findings(experiments, verdict_function()),
            "findings.json differs from the results recomputed from the experiments")
    check_interpretations(interpretations, corrections, experiments)
    environments = sorted({experiment["environment"] for experiment, _ in experiments.values()})
    return {"experiments": len(experiments), "environments": environments, "runner_minutes": used,
            "interpretations": len(interpretations["interpretations"]),
            "corrections": len(corrections["corrections"])}


def verdict_function():
    """Fixture verdicts merge experiments; the archive tooling's own driver revision defines them."""
    sys.path.insert(0, str(HERE.parents[2] / "tests/differential/reference"))
    import entry_lifecycle
    return entry_lifecycle.fixture_verdict


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--directory", type=Path, default=HERE)
    parser.add_argument("--history", type=Path, default=HERE.parents[2],
                        help="Git repository holding the recorded research revisions (default: this checkout)")
    args = parser.parse_args(argv)
    try:
        summary = validate(args.directory, History(args.history))
    except MissingEvidence as error:
        print(f"entry-lifecycle evidence incomplete: {error}", file=sys.stderr)
        return 2
    except (ValueError, KeyError, TypeError) as error:
        print(f"entry-lifecycle evidence invalid: {error}", file=sys.stderr)
        return 1
    print("entry-lifecycle evidence valid: " + json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
