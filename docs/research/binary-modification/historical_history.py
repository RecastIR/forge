#!/usr/bin/env python3
"""Small PATCH replay adapter for the shared research History authority.

No fetch, producer execution, current-source substitution, or receipt-selected
revision is permitted here. Object preflight distinguishes an absent object
from a path that is genuinely absent in an available immutable tree.
"""

import base64
from functools import lru_cache
import json
import os
from pathlib import Path
import sys

os.environ["GIT_NO_LAZY_FETCH"] = "1"
os.environ["GIT_NO_REPLACE_OBJECTS"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evidence_revisions import (  # noqa: E402
    APPLICABILITY_SCOPE, History, MissingEvidence, MissingHistory, Observation,
    compare, sha256,
)


class AvailableHistory(History):
    """Use shared History, adding only explicit object-availability checks."""

    @lru_cache(maxsize=None)
    def _git(self, *args, check=True):
        # One short-lived replay reads one snapshot; never cache between runs.
        return super()._git(*args, check=check)

    def present(self, oid, kind):
        result = self._git("cat-file", "-t", oid, check=False)
        if result.returncode:
            raise MissingHistory(f"historical {kind} object unavailable: {oid}")
        if result.stdout.strip().decode() != kind:
            raise ValueError(f"historical object {oid} is not a {kind}")

    def preflight(self, revision, path, comparison=False):
        commit = self.commit(revision)
        self.present(commit, "commit")
        raw = self._git("cat-file", "commit", commit).stdout
        if not raw.startswith(b"tree "):
            raise ValueError(f"historical commit {commit} lacks its tree")
        oid = raw.splitlines()[0][5:].decode()
        if not path or any(part in ("", ".", "..") for part in path.split("/")):
            raise ValueError(f"unsafe historical Git path: {path!r}")
        parts = path.split("/")
        for index, part in enumerate(parts):
            self.present(oid, "tree")
            tree = self._git("cat-file", "tree", oid).stdout
            found = None
            offset = 0
            while offset < len(tree):
                zero = tree.index(b"\0", offset)
                mode, name = tree[offset:zero].split(b" ", 1)
                member = tree[zero + 1:zero + 21]
                if len(member) != 20:
                    raise ValueError(f"malformed historical tree: {oid}")
                if name == part.encode():
                    if found is not None:
                        raise ValueError(f"ambiguous historical tree member: {path}")
                    found = (mode, member.hex())
                offset = zero + 21
            if found is None:
                return None
            mode, oid = found
            if index != len(parts) - 1:
                if mode != b"40000":
                    if comparison:
                        return None  # The former source path no longer exists.
                    raise ValueError(f"non-directory historical path component: {path}")
            else:
                if comparison and mode in (b"40000", b"120000", b"160000"):
                    # A directory, symlink or submodule is a source change, not
                    # a contradiction in the independently selected authority.
                    if mode != b"160000":
                        self.present(oid, "tree" if mode == b"40000" else "blob")
                    return None
                if mode not in (b"100644", b"100755", b"40000"):
                    raise ValueError(f"nonregular historical path: {path}")
                self.present(oid, "tree" if mode == b"40000" else "blob")
        return oid

    def object_id(self, revision, path):
        expected = self.preflight(revision, path)
        actual = super().object_id(revision, path)
        if actual != expected:
            raise ValueError(f"historical object lookup disagrees for {revision}:{path}")
        return actual

    def read(self, revision, path):
        oid = self.object_id(revision, path)
        if oid is None:
            raise ValueError(f"required historical path absent at {revision}: {path}")
        self.present(oid, "blob")
        return super().read(revision, path)


class ApplicabilityHistory(AvailableHistory):
    """Optional current comparison accepts representation changes as changes."""

    def object_id(self, revision, path):
        expected = self.preflight(revision, path, comparison=True)
        if expected is None:
            return None
        actual = History.object_id(self, revision, path)
        if actual != expected:
            raise ValueError(f"current source object lookup disagrees for {revision}:{path}")
        return actual


def record(history, revision, path):
    raw = history.read(revision, path)
    return {
        "git_blob": history.object_id(revision, path),
        "identity": {"size": len(raw), "sha256": sha256(raw)},
        "bytes": base64.b64encode(raw).decode(),
    }


def run(request):
    history = AvailableHistory(request["history"])
    baseline = history.commit(request["baseline"])
    producer = history.commit(request["producer"])
    capture = history.commit(request["capture"])
    for oid in (baseline, producer, capture):
        history.present(oid, "commit")
    if not history.is_ancestor(baseline, producer):
        raise ValueError("selected historical producer does not descend from the exact research baseline")
    if not history.is_ancestor(baseline, capture):
        raise ValueError("selected historical capture does not descend from the exact research baseline")
    prefix = "docs/research/binary-modification/"
    sources = {name: record(history, producer, prefix + name) for name in request["sources"]}
    capture_path = prefix + "evidence/linux-x86_64-v1"
    capture_tree = history.object_id(capture, capture_path)
    if capture_tree is None:
        raise ValueError("selected historical capture directory is absent")
    history.present(capture_tree, "tree")
    receipt = record(history, capture, capture_path + "/receipt.json")
    native = record(history, capture, capture_path + "/native-probe")
    observation = Observation(
        "PATCH.0 historical producer", producer,
        files={prefix + name: value["identity"]["sha256"] for name, value in sources.items()},
    )
    applicability = compare(ApplicabilityHistory(history.repository), observation, request["applicability"])
    applicability["revision"] = request["applicability"]
    if applicability["status"] != "unknown":
        applicability["revision"] = history.commit(request["applicability"])
    applicability["scope"] = APPLICABILITY_SCOPE
    return {
        "status": "valid", "baseline": baseline, "producer": producer,
        "capture": capture, "capture_tree": capture_tree, "sources": sources,
        "receipt": receipt, "native": native, "applicability": applicability,
    }


if __name__ == "__main__":
    try:
        print(json.dumps(run(json.load(sys.stdin)), sort_keys=True))
    except MissingEvidence as error:
        print(json.dumps({"status": "incomplete", "diagnostic": str(error)}))
        sys.exit(2)
    except (ValueError, KeyError, TypeError) as error:
        print(json.dumps({"status": "invalid", "diagnostic": str(error)}))
        sys.exit(1)
    except OSError as error:
        print(json.dumps({"status": "incomplete", "diagnostic": str(error)}))
        sys.exit(2)
