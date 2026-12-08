"""Record or verify the bounded COMP.2 source inventory, using local Git history.

Examples, from the Forge root:
  python3 docs/research/pcrecomp/source_check.py record --upstream /path/to/upstream
  python3 docs/research/pcrecomp/source_check.py verify --upstream /path/to/upstream \
      --capture docs/research/pcrecomp/evidence/capture.json

The upstream directory contains the five named checkouts from contract.json.
Source bytes always come from committed objects, never checkout files. No fetch
or other network operation is performed. Exit 1 means contradictory evidence;
exit 2 means missing evidence/history. External license metadata is retained
separately and is not counted as locally verified source content.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from urllib.parse import quote, unquote, urlsplit


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent))
from evidence_revisions import History, MissingEvidence, MissingHistory, require_commit, sha256


SCHEMA = "forge.comp2.sources.v1"
SCOPE = ("Checks cited historical source identities, citation inventory and line bounds only. "
         "Does not establish claim support, semantic correctness, execution, qualification or "
         "applicability to another revision. External license metadata is not byte-verified.")
EXTERNAL_STATUS = "metadata verified, no local bytes retained"
DOCUMENTS = (
    "docs/research/pcrecomp/translation-and-certification.md",
    "docs/research/pcrecomp/memory-execution-runtime.md",
    "docs/research/pcrecomp/ecosystem-preservation-build.md",
    "docs/research/pcrecomp-comparative-investigation.md",
    "docs/research/pcrecomp/README.md",
)
LOCAL = {
    "RecastIR/forge": "forge",
    "sp00nznet/pcrecomp": "pcrecomp",
    "sp00nznet/redalert2-recomp": "redalert2-recomp",
    "sp00nznet/civ3": "civ3",
    "sp00nznet/kotor-recomp": "kotor-recomp",
    "sp00nznet/systemes3recomp": "systemes3recomp",
}
BLOB_URL = re.compile(r"https://github\.com/[^\s/<>]+/[^\s/<>]+/blob/[^\s)\]>\"`]+")
LINES = re.compile(r"L([1-9][0-9]*)(?:-L([1-9][0-9]*))?\Z")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def parse_url(url):
    require(isinstance(url, str), "source URL must be a string")
    parsed = urlsplit(url)
    parts = parsed.path.split("/", 5)
    require(parsed.scheme == "https" and parsed.netloc == "github.com"
            and len(parts) == 6 and parts[3] == "blob" and not parsed.query,
            f"invalid GitHub blob URL: {url}")
    repository = "/".join(parts[1:3])
    revision = require_commit(parts[4], url)
    path = unquote(parts[5])
    require(path and not path.startswith("/") and "\\" not in path
            and all(part not in ("", ".", "..") for part in path.split("/")),
            f"invalid repository path: {url}")
    span = None
    if parsed.fragment.startswith("L"):
        match = LINES.fullmatch(parsed.fragment)
        require(match is not None, f"malformed source line range: {url}")
        span = [int(match[1]), int(match[2] or match[1])]
        require(span[0] <= span[1], f"reversed source line range: {url}")
    return (repository, revision, path), span


def source_url(key):
    repository, revision, path = key
    return f"https://github.com/{repository}/blob/{revision}/{quote(path, safe='/')}"


def collect_citations():
    documents, citations = [], {}
    for name in DOCUMENTS:
        document = ROOT / name
        if not document.exists():
            continue
        raw = document.read_bytes()
        documents.append({"path": name, "sha256": sha256(raw)})
        for url in sorted(set(BLOB_URL.findall(raw.decode("utf-8")))):
            key, span = parse_url(url)
            reference = {"document": name, "url": url}
            if span:
                reference["lines"] = span
            citations.setdefault(key, []).append(reference)
    if not documents:
        raise MissingEvidence("none of the bounded COMP.2 research documents are present")
    require(citations, "research documents contain no commit-pinned GitHub blob citations")
    return documents, citations


class SourceHistory(History):
    """Add object-presence diagnostics to the shared historical reader."""

    def _git(self, *args, check=True):
        # Partial clones must not fetch implicitly; local replacement refs must
        # not substitute different objects for the published commit identities.
        environment = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"}
        result = subprocess.run(["git", "-C", str(self.repository), *args],
                                capture_output=True, env=environment)
        if check and result.returncode:
            raise ValueError(f"git {' '.join(args)} failed: {result.stderr.decode(errors='replace').strip()}")
        return result

    def commit(self, revision):
        require_commit(revision, "historical source")
        resolved = super().commit(revision)
        require(resolved == revision, f"recorded identity is not a commit object: {revision}")
        return resolved

    def require_object(self, object_id, kind, label):
        result = self._git("cat-file", "-t", object_id, check=False)
        if result.returncode:
            raise MissingHistory(f"missing Git object {object_id} for {label} in {self.repository}; "
                                 "supply complete local history; no fetch was attempted")
        require(result.stdout.strip() == kind.encode(), f"{label} is not a Git {kind}")

    def tree(self, revision):
        commit = self.commit(revision)
        tree = self._git("rev-parse", "--verify", f"{commit}^{{tree}}", check=False)
        if tree.returncode:
            raise MissingHistory(f"missing tree for {commit} in {self.repository}")
        object_id = tree.stdout.decode().strip()
        self.require_object(object_id, "tree", commit)
        return object_id

    def source(self, revision, path):
        # Check each containing tree so missing partial-clone objects cannot be
        # mistaken for an absent cited path. cat-file reads never fetch objects.
        self.tree(revision)
        parts = PurePosixPath(path).parts
        for length in range(1, len(parts)):
            parent = "/".join(parts[:length])
            tree = self.object_id(revision, parent)
            require(tree is not None, f"source directory absent at {revision}: {parent}")
            self.require_object(tree, "tree", f"{revision}:{parent}")
        blob = self.object_id(revision, path)
        require(blob is not None, f"source path absent at {revision}: {path}")
        self.require_object(blob, "blob", f"{revision}:{path}")
        raw = self.read(revision, path)
        actual_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(blob == actual_blob, f"Git blob content mismatch: {revision}:{path}")
        lines = raw.count(b"\n") + int(bool(raw) and not raw.endswith(b"\n"))
        return {"git_blob": blob, "sha256": sha256(raw), "bytes": len(raw), "line_count": lines}


def external_index(data):
    rows = data.get("external_metadata", [])
    require(isinstance(rows, list), "external_metadata must be an array")
    indexed = {}
    fields = {"repository", "revision", "path", "url", "git_blob", "bytes", "verification", "provenance"}
    for row in rows:
        require(isinstance(row, dict) and fields <= row.keys()
                and row.keys() <= fields | {"references"}, "invalid external metadata fields")
        key, span = parse_url(row["url"])
        require(key == (row["repository"], row["revision"], row["path"])
                and row["url"] == source_url(key) and span is None,
                "external URL must identify its recorded source without an anchor")
        require(key[0] not in LOCAL, "local source cannot be downgraded to metadata-only evidence")
        require(PurePosixPath(key[2]).name.upper().split(".")[0] == "LICENSE",
                "external metadata exception is limited to license files")
        require(re.fullmatch(r"[0-9a-f]{40}", row["git_blob"]) is not None
                and type(row["bytes"]) is int and row["bytes"] >= 0,
                "invalid external blob identity or byte count")
        require(row["verification"] == EXTERNAL_STATUS and isinstance(row["provenance"], str)
                and row["provenance"], "external evidence must state its metadata-only provenance")
        require(key not in indexed, f"duplicate external source: {key}")
        indexed[key] = {name: row[name] for name in sorted(fields)}
    return indexed


def build_inventory(upstream, metadata):
    documents, citations = collect_citations()
    contract = read_json(HERE / "contract.json")
    require(isinstance(contract, dict) and contract.get("schema") in
            ("forge.comp2.probe-contract.v1", "forge.comp2.probe-contract.v2"),
            "wrong COMP.2 contract schema")
    pins = contract["repositories"]
    require(set(pins) == set(LOCAL.values()), "COMP.2 contract repository inventory differs")
    histories, repositories = {}, []
    for repository, name in sorted(LOCAL.items()):
        revision = require_commit(pins[name], name)
        history = SourceHistory(ROOT if name == "forge" else upstream / name)
        histories[repository] = history
        repositories.append({"repository": repository, "revision": revision,
                             "git_tree": history.tree(revision)})

    sources, external = [], []
    for key, references in sorted(citations.items()):
        repository, revision, path = key
        if repository not in histories:
            if key not in metadata:
                raise MissingEvidence(f"no local repository or retained license metadata for {source_url(key)}")
            require(all("lines" not in row for row in references),
                    f"line bounds cannot be checked without source bytes: {source_url(key)}")
            external.append({**metadata[key], "references": references})
            continue
        identity = histories[repository].source(revision, path)
        for reference in references:
            if "lines" in reference:
                require(reference["lines"][1] <= identity["line_count"],
                        f"out-of-range citation ({identity['line_count']} source lines): {reference['url']}")
        sources.append({"repository": repository, "revision": revision, "path": path,
                        "url": source_url(key), **identity, "references": references})
    require(set(metadata) == {parse_url(row["url"])[0] for row in external},
            "unreferenced external metadata; update the explicit license inventory")
    return {"schema": SCHEMA, "scope": SCOPE, "documents": documents,
            "repositories": repositories, "sources": sources, "external_metadata": external}


def check_equal(recorded, expected, label="inventory"):
    if type(recorded) is not type(expected):
        raise ValueError(f"{label}: recorded type differs")
    if isinstance(expected, dict):
        require(recorded.keys() == expected.keys(), f"{label}: recorded fields differ")
        for key in expected:
            check_equal(recorded[key], expected[key], f"{label}.{key}")
    elif isinstance(expected, list):
        require(len(recorded) == len(expected), f"{label}: recorded item count differs")
        for index, (old, new) in enumerate(zip(recorded, expected)):
            check_equal(old, new, f"{label}[{index}]")
    else:
        require(recorded == expected, f"{label}: recorded {recorded!r}, expected {expected!r}")


def check_capture(path, repositories):
    capture = read_json(path)
    require(isinstance(capture, dict) and capture.get("schema") in
            ("forge.comp2.capture.v1", "forge.comp2.capture.v2"),
            "wrong capture schema")
    expected = {LOCAL[row["repository"]]: {"revision": row["revision"], "git_tree": row["git_tree"]}
                for row in repositories}
    check_equal(capture.get("repositories"), expected, "capture.repositories")
    return len(expected)


def run(args):
    retained = read_json(args.manifest)
    require(isinstance(retained, dict), "source inventory must be an object")
    if args.command == "verify":
        require(retained.get("schema") == SCHEMA, "wrong source inventory schema")
        documents = retained.get("documents")
        require(isinstance(documents, list), "recorded document inventory must be an array")
        for document in documents:
            require(isinstance(document, dict), "recorded document must be an object")
            name = document.get("path")
            require(name in DOCUMENTS, f"document outside bounded source scope: {name}")
            if not (ROOT / name).is_file():
                raise MissingEvidence(f"recorded research document is absent: {name}")
    generated = build_inventory(args.upstream, external_index(retained))
    if args.command == "verify":
        check_equal(retained, generated)
    if args.capture:
        checked_trees = check_capture(args.capture, generated["repositories"])
    else:
        checked_trees = 0
    if args.command == "record":
        args.manifest.write_text(json.dumps(generated, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    references = [ref for row in generated["sources"] for ref in row["references"]]
    return {"status": "passed", "operation": args.command, "documents": len(generated["documents"]),
            "local_source_blobs_verified": len(generated["sources"]),
            "local_citations_checked": len(references),
            "line_ranges_checked": sum("lines" in row for row in references),
            "external_metadata_records": len(generated["external_metadata"]),
            "external_content_verification": "not performed; metadata retained with stated provenance",
            "capture_repository_trees_verified": checked_trees, "scope": SCOPE}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("record", "verify"))
    parser.add_argument("--upstream", required=True, type=Path,
                        help="directory containing the five upstream Git checkouts")
    parser.add_argument("--manifest", type=Path, default=HERE / "sources.json")
    parser.add_argument("--capture", type=Path,
                        help="also compare capture.json repository trees with historical objects")
    args = parser.parse_args()
    try:
        result, status = run(args), 0
    except (MissingEvidence, OSError) as error:
        result, status = {"status": "incomplete", "reason": str(error)}, 2
    except (ValueError, KeyError, TypeError, UnicodeError) as error:
        result, status = {"status": "failed", "reason": str(error)}, 1
    print(json.dumps(result, indent=2))
    return status


if __name__ == "__main__":
    sys.exit(main())
