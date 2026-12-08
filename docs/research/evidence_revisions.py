"""Bind retained research observations to the Git revisions that produced them.

Historical integrity and current applicability are separate questions:

- History reads a file exactly as a recorded revision committed it. It never
  consults the working tree, so later development cannot change what an old
  observation is checked against.
- compare() and assess() report whether the source identities recorded for an
  observation, or a declared source scope, are unchanged at another revision.
  They compare identities only. They do not judge semantic equivalence, and they
  do not compare toolchains, hosts or other execution conditions.

A missing revision or object is missing evidence (MissingHistory). A recorded
identity that disagrees with the available objects is contradictory evidence
(ValueError). Callers must keep the two outcomes distinct.
"""

from dataclasses import dataclass, field
import hashlib
from pathlib import Path
import re
import subprocess


UNCHANGED, CHANGED, REQUALIFIED, UNKNOWN = "unchanged", "changed", "requalified", "unknown"

APPLICABILITY_SCOPE = (
    "Compares recorded source identities only. Toolchains, hosts, dependencies outside the "
    "listed scope and execution conditions are not compared. 'unchanged' and 'requalified' do "
    "not by themselves establish that the current implementation is qualified, and 'changed' "
    "does not invalidate the historical observation.")

COMMIT = re.compile(r"[0-9a-f]{40}\Z")


class MissingEvidence(LookupError):
    """Required evidence is absent. This is distinct from contradictory evidence."""


class MissingHistory(MissingEvidence):
    """A recorded revision is absent from the history repository."""


class History:
    """Read committed objects from one Git repository, never from its working tree.

    Successful commit IDs and blob bytes are immutable and reused for this
    reader's lifetime. Named refs, missing objects and ancestry remain live Git
    queries, so a later commit or fetch is visible to the same reader.
    """

    def __init__(self, repository):
        self.repository = Path(repository).resolve()
        self._commits = set()
        self._blobs = {}
        result = self._git("rev-parse", "--is-shallow-repository", check=False)
        if result.returncode != 0:
            raise MissingEvidence(f"not a Git repository: {self.repository}")
        self.shallow = result.stdout.strip() == b"true"

    def _git(self, *args, check=True):
        result = subprocess.run(["git", "-C", str(self.repository), *args], capture_output=True)
        if check and result.returncode != 0:
            raise ValueError(f"git {' '.join(args)} failed: {result.stderr.decode(errors='replace').strip()}")
        return result

    def commit(self, revision):
        """Return the full commit ID for a recorded or requested revision."""
        if not isinstance(revision, str) or not revision:
            raise ValueError(f"invalid revision: {revision!r}")
        if revision in self._commits:
            return revision
        result = self._git("rev-parse", "--verify", "--quiet", revision + "^{commit}", check=False)
        if result.returncode != 0:
            shallow = " The repository is shallow." if self.shallow else ""
            raise MissingHistory(
                f"revision {revision} is not available in {self.repository}.{shallow} Fetch it, "
                f"for example with 'git fetch origin {revision}', or pass --history with a "
                "repository that contains it. Current files are never substituted.")
        commit = result.stdout.decode().strip()
        self._commits.add(commit)
        return commit

    def object_id(self, revision, path):
        """Return the blob or tree ID of path at revision, or None if the path is absent."""
        commit = self.commit(revision)
        result = self._git("rev-parse", "--verify", "--quiet", f"{commit}:{path}", check=False)
        return result.stdout.decode().strip() if result.returncode == 0 else None

    def read(self, revision, path):
        """Return the committed bytes of path. A recorded path must exist at its revision."""
        commit = self.commit(revision)
        key = (commit, path)
        if key in self._blobs:
            return self._blobs[key]
        result = self._git("cat-file", "blob", f"{commit}:{path}", check=False)
        if result.returncode != 0:
            raise ValueError(f"{path} is not a file at recorded revision {commit}")
        self._blobs[key] = result.stdout
        return result.stdout

    def is_ancestor(self, older, newer):
        older, newer = self.commit(older), self.commit(newer)
        result = self._git("merge-base", "--is-ancestor", older, newer, check=False)
        if result.returncode not in (0, 1):
            raise MissingHistory(f"cannot determine whether {older} precedes {newer}: "
                                 f"{result.stderr.decode(errors='replace').strip()}")
        # A shallow boundary can hide the path between two present commits. Only a full
        # history can show that one revision does not descend from another.
        shallow = self._git("rev-parse", "--is-shallow-repository").stdout.strip() == b"true"
        if result.returncode == 1 and shallow:
            raise MissingHistory(
                f"cannot establish whether {newer} descends from {older} in the shallow repository "
                f"{self.repository}. Deepen it, for example with 'git fetch --unshallow origin', or pass "
                "--history with a complete repository.")
        return result.returncode == 0

    def changed_paths(self, old, new, paths):
        result = self._git("diff", "--name-only", "--no-renames", self.commit(old), self.commit(new), "--", *paths)
        return sorted(result.stdout.decode().splitlines())


def require_commit(value, label):
    if not isinstance(value, str) or not COMMIT.fullmatch(value):
        raise ValueError(f"invalid recorded commit: {label}")
    return value


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class Observation:
    """One retained observation and the source scope it depended on.

    files maps paths to the SHA-256 digests the record states. trees names a declared
    scope compared by Git object identity, for records that state no file digests.
    """

    name: str
    revision: str
    files: dict = field(default_factory=dict)
    trees: tuple = ()

    def __post_init__(self):
        require_commit(self.revision, self.name)
        if not self.files and not self.trees:
            raise ValueError(f"observation has no source scope: {self.name}")


def compare(history, observation, target):
    """Classify one observation's recorded source identities at target."""
    report = {"observation": observation.name, "recorded_revision": observation.revision}
    try:
        target = history.commit(target)
        history.commit(observation.revision)
        changed = []
        for path, digest in sorted(observation.files.items()):
            current = history.object_id(target, path)
            if current is None or sha256(history.read(target, path)) != digest:
                changed.append(path)
        if observation.trees:
            moved = [path for path in observation.trees
                     if history.object_id(observation.revision, path) != history.object_id(target, path)]
            if moved:
                changed.extend(history.changed_paths(observation.revision, target, moved) or moved)
    except MissingHistory as error:
        return {**report, "status": UNKNOWN, "reason": str(error)}
    report["status"] = CHANGED if changed else UNCHANGED
    if changed:
        report["changed_paths"] = sorted(set(changed))
    return report


def assess(history, observation, target, subsequent=()):
    """Assess an observation at target, with later observations of the same subject.

    The historical observation itself is never altered. Later observations must already
    have passed their own historical integrity check before they are offered here.
    """
    report = compare(history, observation, target)
    if report["status"] == UNCHANGED:
        return report
    later = [compare(history, item, target) for item in subsequent]
    applicable = [item for item in later if item["status"] == UNCHANGED]
    if later:
        report["subsequent"] = later
    if applicable:
        report["historical_status"] = report["status"]
        report["status"] = REQUALIFIED
        report["requalified_by"] = applicable[-1]["observation"]
    elif report["status"] == CHANGED and any(item["status"] == UNKNOWN for item in later):
        report["status"] = UNKNOWN
        report["reason"] = "a later observation could not be compared"
    return report
