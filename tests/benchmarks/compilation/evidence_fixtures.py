"""Small copied native records for offline evidence tests; never executes products."""

import copy
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from zipfile import ZipFile

import contracts


ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = ROOT / "docs/research/compilation-scalability/native-a36f45f-observer-qualification.zip"


class GitFixture:
    """Synthetic test input only; each restored repository owns all its bytes.

    The caller owns the enclosing TemporaryDirectory and registers its cleanup
    before construction or copying. No History object or validation result is
    retained here. Templates live only for their owning unittest class.
    """

    def __init__(self, repository):
        self.repository = Path(repository)

    def git(self, *arguments):
        environment = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                       "GIT_AUTHOR_NAME": "Forge", "GIT_AUTHOR_EMAIL": "forge@example.invalid",
                       "GIT_COMMITTER_NAME": "Forge", "GIT_COMMITTER_EMAIL": "forge@example.invalid"}
        return subprocess.run(["git", "-C", str(self.repository), *arguments], env=environment,
                              capture_output=True, check=True,
                              timeout=contracts.GIT_TIMEOUT_SECONDS).stdout.strip()

    def initialize(self):
        self.repository.mkdir()
        # Hooks and user/system template files are not inputs to these fixtures.
        # Omitting the default sample hooks also avoids copying and retiring them
        # for every private restoration.
        self.git("-c", "init.defaultBranch=main", "init", "--template=", "-q")

    def commit(self, sources, message="source snapshot"):
        for name, content in sources.items():
            path = self.repository / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD").decode()

    def restore(self, repository):
        # Plain copies preserve loose objects for the corruption controls. Never
        # use hardlinks, alternates, shared refs, or a live Git process here.
        shutil.copytree(self.repository, repository, copy_function=shutil.copyfile)
        return GitFixture(repository)


def synthetic_history_sources(producer_names):
    """Freeze measured semantics; retain live auxiliary scripts as test facts.

    These five summary/validation scripts are outside SOURCE_CONTRACT and the
    measured producer contract. Synthetic captures record their own hashes;
    actual historical capture verification still reads their original Git bytes.
    """
    return _synthetic_history_sources(producer_names, contracts.read_source_fixture())


def synthetic_build1a_history_sources(producer_names):
    """Use exact reviewed BUILD.1a bytes, with declared live test auxiliaries."""
    return _synthetic_history_sources(producer_names, contracts.read_build1a_source_fixture())


def _synthetic_history_sources(producer_names, sources):
    auxiliary = {"summarize.py", "test_harness.py", "test_observer.py", "test_summary.py", "verify.py"}
    for name in producer_names:
        path = f"{contracts.PRODUCER_DIRECTORY}/{name}"
        if path not in sources:
            if name not in auxiliary:
                raise ValueError("unreviewed synthetic historical source: " + name)
            sources[path] = (ROOT / path).read_bytes()
    return sources


@lru_cache(maxsize=4)
def native_records(workload="wide-1000"):
    names = (f"{workload}-O0-r1", f"{workload}-O2-r1")
    with ZipFile(ARCHIVE) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        family, size = workload.rsplit("-", 1)
        manifest["configuration"].update(families=family, sizes=size, repetitions=1, inputs=None)
        rows = [json.loads(archive.read(f"runs/{name}/receipt.json")) for name in names]
        source = json.loads(archive.read(f"{workload}-input.json"))
        logs = {f"runs/{name}/{stream}.txt": archive.read(f"runs/{name}/{stream}.txt")
                for name in names for stream in ("stdout", "stderr")}
    return manifest, rows, source, logs


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def write_rows(root, rows):
    write_json(root / "results.json", rows)
    for row in rows:
        if "receipt" in row:
            write_json(root / "runs" / row["id"] / "receipt.json", row)


def completion(rows, *, wall_seconds=1):
    return {"cells": len(rows), "statuses": {status: sum(row["status"] == status for row in rows)
                                             for status in sorted({row["status"] for row in rows})},
            "wall_seconds": wall_seconds, "native_environment": True,
            "successful_native_cells": sum(row["status"] == "passed" for row in rows)}


def write_native_experiment(root, *, keep_output=False, workload="wide-1000"):
    manifest, rows, source, logs = copy.deepcopy(native_records(workload))
    root.mkdir(parents=True, exist_ok=True)
    write_json(root / "manifest.json", manifest)
    write_json(root / f"{workload}-input.json", source)
    for relative, content in logs.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    if keep_output:
        # These are test bytes, not native products. Size is kept coherent with
        # the recorded counter so the artifact-hash negative control is isolated.
        for row in rows:
            path = root / "runs" / row["id"] / "work/program"
            path.parent.mkdir(parents=True, exist_ok=True)
            content = b"x" * row["output_bytes"]
            path.write_bytes(content)
            row["output_sha256"] = hashlib.sha256(content).hexdigest()
    write_rows(root, rows)
    write_json(root / "completion.json", completion(rows))
    return manifest, rows, source
