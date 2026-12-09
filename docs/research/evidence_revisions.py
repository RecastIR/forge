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
import math
from pathlib import Path
import re
import subprocess
from types import MappingProxyType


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
    """A recorded revision or required Git operation is unavailable."""


class History:
    """Read committed objects from one Git repository, never from its working tree."""

    def __init__(self, repository, *, timeout=None):
        self.repository = Path(repository).resolve()
        if timeout is not None and (type(timeout) not in (int, float)
                                    or not math.isfinite(timeout) or timeout <= 0):
            raise ValueError("Git subprocess timeout must be a positive finite duration")
        self.timeout = timeout
        result = self._git("rev-parse", "--is-shallow-repository", check=False)
        if result.returncode != 0:
            raise MissingEvidence(f"not a Git repository: {self.repository}")
        self.shallow = result.stdout.strip() == b"true"

    def _git(self, *args, check=True, input=None):
        try:
            result = subprocess.run(["git", "-C", str(self.repository), *args], capture_output=True,
                                    input=input, timeout=self.timeout)
        except subprocess.TimeoutExpired as error:
            raise MissingHistory(f"Git subprocess deadline exceeded ({self.timeout} seconds): "
                                 f"git {' '.join(args)} in {self.repository}") from error
        if check and result.returncode != 0:
            raise ValueError(f"git {' '.join(args)} failed: {result.stderr.decode(errors='replace').strip()}")
        return result

    def commit(self, revision):
        """Return the full commit ID for a recorded or requested revision."""
        if not isinstance(revision, str) or not revision:
            raise ValueError(f"invalid revision: {revision!r}")
        result = self._git("rev-parse", "--verify", "--quiet", revision + "^{commit}", check=False)
        if result.returncode != 0:
            shallow = " The repository is shallow." if self.shallow else ""
            raise MissingHistory(
                f"revision {revision} is not available in {self.repository}.{shallow} Fetch it, "
                f"for example with 'git fetch origin {revision}', or pass --history with a "
                "repository that contains it. Current files are never substituted.")
        return result.stdout.decode().strip()

    def object_id(self, revision, path):
        """Return the blob or tree ID of path at revision, or None if the path is absent."""
        if isinstance(revision, str) and COMMIT.fullmatch(revision):
            # A full object identity cannot move between queries. Peel it as a
            # commit while resolving the path, avoiding a separate successful
            # revision lookup for every path in an applicability scope.
            result = self._git("rev-parse", "--verify", "--quiet", f"{revision}^{{commit}}:{path}", check=False)
            if result.returncode == 0:
                return result.stdout.decode().strip()
            # An absent path is different from an unavailable/non-commit
            # revision. Recheck that distinction only on the failure path.
            self.commit(revision)
            return None
        commit = self.commit(revision)
        result = self._git("rev-parse", "--verify", "--quiet", f"{commit}:{path}", check=False)
        return result.stdout.decode().strip() if result.returncode == 0 else None

    def read(self, revision, path):
        """Return the committed bytes of path. A recorded path must exist at its revision."""
        commit = self.commit(revision)
        result = self._git("cat-file", "blob", f"{commit}:{path}", check=False)
        if result.returncode != 0:
            raise ValueError(f"{path} is not a file at recorded revision {commit}")
        return result.stdout

    def read_many(self, revision, paths, *, allow_missing=False):
        """Read one invocation's immutable source snapshot with two Git queries.

        Resolve a movable revision once, then ask one cat-file process
        for every distinct path at that commit. All bytes and the mapping belong
        to the caller; this History retains no source or revision cache. A later
        call reads again, including after a missing object or moved reference.
        The caller's optional timeout applies to each Git operation.
        Never return a partial mapping after a missing or malformed response.
        With allow_missing, a path absent from the committed tree maps to None;
        a missing repository object still raises MissingHistory. This distinction
        lets applicability report a deleted source as changed without caching it.
        """
        if type(allow_missing) is not bool:
            raise ValueError("allow_missing must be boolean")
        paths = tuple(dict.fromkeys(paths))
        if any(not isinstance(path, str) or not path or any(character in path for character in "\0\r\n")
               for path in paths):
            raise ValueError("invalid path for Git batch source read")
        commit = self.commit(revision)
        requests = [f"{commit}:{path}" for path in paths]
        result = self._git("cat-file", "--batch", input="".join(name + "\n" for name in requests).encode(),
                           check=False)
        if result.returncode:
            raise MissingHistory(f"Git batch source read failed at {commit}: "
                                 f"{result.stderr.decode(errors='replace').strip()}")
        sources, offset = {}, 0
        for path, request in zip(paths, requests):
            end = result.stdout.find(b"\n", offset)
            if end == -1:
                raise MissingHistory(f"incomplete Git batch header for {commit}:{path}")
            header = result.stdout[offset:end]
            if header == request.encode() + b" missing":
                if self.object_id(commit, path) is not None:
                    raise MissingHistory(f"missing Git blob for {commit}:{path}; fetch complete local history")
                if allow_missing:
                    sources[path] = None
                    offset = end + 1
                    continue
                raise ValueError(f"{path} is not a file at recorded revision {commit}")
            match = re.fullmatch(rb"([0-9a-f]{40}|[0-9a-f]{64}) blob (0|[1-9][0-9]*)", header)
            if match is None:
                raise ValueError(f"malformed Git batch blob header for {commit}:{path}")
            size = int(match[2])
            start, offset = end + 1, end + 1 + size
            if offset >= len(result.stdout) or result.stdout[offset:offset + 1] != b"\n":
                raise MissingHistory(f"incomplete Git batch blob for {commit}:{path}")
            raw = result.stdout[start:offset]
            hasher = hashlib.sha1 if len(match[1]) == 40 else hashlib.sha256
            identity = hasher(b"blob " + str(size).encode() + b"\0" + raw).hexdigest().encode()
            if identity != match[1]:
                raise ValueError(f"Git batch blob content identity mismatch for {commit}:{path}")
            sources[path] = raw
            offset += 1
        if offset != len(result.stdout):
            raise ValueError("unexpected trailing Git batch source response")
        return MappingProxyType(sources)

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
        if observation.files:
            sources = history.read_many(target, sorted(observation.files), allow_missing=True)
            for path, digest in sorted(observation.files.items()):
                if sources[path] is None or sha256(sources[path]) != digest:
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
