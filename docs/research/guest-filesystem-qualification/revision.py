#!/usr/bin/env python3
"""Small bridge to Forge's shared committed-source identity authority."""

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
from evidence_revisions import History, MissingEvidence, require_commit, sha256  # noqa: E402

BASELINE = "34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f"
PREFIX = "docs/research/guest-filesystem-qualification"
SOURCE_SCOPE_V1 = "forge-fs-producer-v1"
SOURCE_SCOPE_V2 = "forge-fs-producer-v2"


def source_paths(kind, platform, scope=SOURCE_SCOPE_V1):
    if scope not in (SOURCE_SCOPE_V1, SOURCE_SCOPE_V2):
        raise MissingEvidence(f"unreviewed producer source scope: {scope}; assess applicability explicitly")
    producer = "model.go" if kind == "model" else ("windows.cpp" if platform == "windows" else "posix.cpp")
    paths = [f"{PREFIX}/{name}" for name in
            (producer, "capture/main.go", "revision.py", "validate.py")] + ["docs/research/evidence_revisions.py"]
    if scope == SOURCE_SCOPE_V2 and kind == "model":
        paths.append(f"{PREFIX}/lifecycle.py")
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-revision", required=True)
    parser.add_argument("--kind", choices=("model", "native"), required=True)
    parser.add_argument("--platform", choices=("model", "windows", "darwin", "linux"), required=True)
    args = parser.parse_args()
    history = History(ROOT)
    expected = require_commit(args.expected_revision, "expected revision")
    revision = history.commit("HEAD")
    if revision != expected:
        raise ValueError(f"checkout {revision} does not match requested producer {expected}")
    if not history.is_ancestor(BASELINE, revision):
        raise ValueError("capture revision does not descend from audited FS.1 baseline")
    paths = source_paths(args.kind, args.platform, SOURCE_SCOPE_V2)
    sources = {path: sha256((ROOT / path).read_bytes()) for path in paths}
    for path, digest in sources.items():
        if history.object_id(revision, path) is None or sha256(history.read(revision, path)) != digest:
            raise ValueError(f"uncommitted producer source: {path}; commit before capture")
    print(json.dumps({"source_revision": revision, "source_files": sources,
                      "audited_baseline": BASELINE, "committed_source": True,
                      "source_scope": SOURCE_SCOPE_V2}, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except MissingEvidence as error:
        print(f"INCOMPLETE: {error}", file=sys.stderr)
        sys.exit(2)
    except (ValueError, OSError) as error:
        print(f"FAILED: {error}", file=sys.stderr)
        sys.exit(1)
