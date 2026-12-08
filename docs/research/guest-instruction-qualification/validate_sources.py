"""Check CPU.3a historical source identities and local research links, offline.

Optional caches verify the bytes supplied locally, without claiming a fresh
download. This checks historical integrity; it does not assess applicability to
the current implementation, toolchain or host, or establish qualification.
"""

import argparse
from datetime import date
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys
from urllib.parse import unquote, urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REPORT = HERE.parent / "guest-instruction-qualification.md"
sys.path.insert(0, str(HERE.parent))
from evidence_revisions import History, require_commit, sha256
from inventory import unique_keys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(), object_pairs_hook=unique_keys)


def check_identity(row, raw, blob=None):
    actual = {"sha256": sha256(raw), "bytes": len(raw), "lines": len(raw.splitlines())}
    if "git_blob" in row:
        actual["git_blob"] = blob or hashlib.sha1(
            b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(all(row[key] == value for key, value in actual.items()),
            f"source content mismatch: {row['path']}")


def check_metadata(row):
    require_commit(row["revision"], row["path"])
    path = PurePosixPath(row["path"])
    require(not path.is_absolute() and ".." not in path.parts, "non-repository source path")
    require(re.fullmatch(r"[0-9a-f]{64}", row["sha256"]), "invalid SHA-256")
    if "git_blob" in row:
        require(re.fullmatch(r"[0-9a-f]{40}", row["git_blob"]), "invalid Git blob ID")
    require(all(type(row[key]) is int and row[key] >= 0 for key in ("bytes", "lines")),
            "invalid source size or line count")
    date.fromisoformat(row["retrieved"])
    expected = {f"https://raw.githubusercontent.com/{row['repository']}/{row['revision']}/{path}",
                f"https://github.com/{row['repository']}/blob/{row['revision']}/{path}"}
    require(row["url"] in expected, "upstream URL does not identify its recorded source")


def check_markdown(files):
    pinned, relative = set(), set()
    for document in [REPORT, *sorted(HERE.glob("*.md"))]:
        text = document.read_text()
        # These documents use ordinary fenced examples; example links are not navigation.
        prose = re.sub(r"^```[^\n]*\n.*?^```\s*$", "", text, flags=re.M | re.S)
        urls = re.findall(r"https://github\.com/RecastIR/forge/blob/[^\s)\]>]+", prose)
        for url in urls:
            parsed = urlsplit(url)
            parts = parsed.path.split("/", 5)
            revision, path = parts[4], unquote(parts[5])
            require_commit(revision, str(document))
            key = (revision, path)
            require(key in files, f"pinned Forge link lacks inventory entry: {url}")
            if parsed.fragment.startswith("L"):
                lines = re.fullmatch(r"L([1-9][0-9]*)(?:-L([1-9][0-9]*))?", parsed.fragment)
                require(lines is not None, f"malformed line range: {url}")
                first, last = int(lines[1]), int(lines[2] or lines[1])
                require(first <= last <= files[key]["lines"], f"out-of-range lines: {url}")
            pinned.add(url)

        targets = re.findall(r"\]\(([^\s)]+)(?:\s+\"[^\"]*\")?\)", prose)
        targets += re.findall(r"^\[[^\]]+\]:\s*(\S+)", prose, flags=re.M)
        for target in targets:
            parsed = urlsplit(target.strip("<>"))
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            resolved = (document.parent / unquote(parsed.path)).resolve()
            require(resolved.is_relative_to(ROOT), f"relative link escapes repository: {target}")
            require(resolved.exists(), f"missing relative artifact from {document.name}: {target}")
            relative.add((document.relative_to(ROOT).as_posix(), target))

    ids = re.findall(r"^\|\s*\*\*(CPU-QD[0-9]+)\s", REPORT.read_text(), flags=re.M)
    require(len(ids) == len(set(ids)) == 12 and set(ids) == {f"CPU-QD{i}" for i in range(1, 13)},
            "expected twelve unique CPU-QD decision ledger rows")
    return {"pinned_forge_links_checked": len(pinned), "relative_links_checked": len(relative),
            "decision_ids_checked": len(ids)}


def validate(args):
    data = read_json(args.inventory)
    require(data["kind"] == "source-inspection-inventory" and data["task"] == "CPU.3a",
            "wrong source inventory")
    date.fromisoformat(data["research_date"])
    history, files = History(ROOT), {}
    for project in data["projects"]:
        require(project["repository"] == "RecastIR/forge", "unexpected local project")
        revision = require_commit(project["revision"], project["repository"])
        for row in project["files"]:
            key = (revision, row["path"])
            require(key not in files, f"duplicate historical file: {key}")
            check_identity(row, history.read(revision, row["path"]),
                           history.object_id(revision, row["path"]))
            files[key] = row

    cached = {}
    if args.unicorn_cache:
        for row in read_json(args.unicorn_cache):
            require(row["encoding"] == "utf-8", "expected UTF-8 Unicorn cache")
            require(row["path"] not in cached, "duplicate Unicorn cache path")
            cached[row["path"]] = row
    seen, checked = set(), []
    for row in data["upstream"]:
        check_metadata(row)
        key = (row["repository"], row["revision"], row["path"])
        require(key not in seen, "duplicate upstream identity")
        seen.add(key)
        if row["repository"] == "llvm/llvm-project" and args.llvm_cache:
            raw = (args.llvm_cache / PurePosixPath(row["path"]).name).read_bytes()
        elif row["repository"] == "unicorn-engine/unicorn" and args.unicorn_cache:
            entry = cached[row["path"]]
            require(entry["display_url"] == row["url"] and entry["sha"] == row["git_blob"],
                    "Unicorn cache identity mismatch")
            raw = entry["content"].encode("utf-8")
        else:
            continue
        check_identity(row, raw)
        checked.append("/".join(key))

    documents = set()
    for row in data["documents"]:
        require(row["id"] not in documents, "duplicate document identity")
        documents.add(row["id"])
        date.fromisoformat(row["accessed"])
        require(urlsplit(row["url"]).scheme == "https" and row["identity"] and row["status"],
                "incomplete primary document metadata")
        require(row["sections"] and all(isinstance(s, str) and s for s in row["sections"]),
                "missing inspected document sections")

    return {"historical_forge_files_verified": len(files), **check_markdown(files),
            "upstream_metadata_checked": len(seen), "upstream_cached_contents_verified": len(checked),
            "primary_documents_metadata_checked": len(documents),
            "external_downloads": "not performed; optional caches checked only as supplied",
            "current_semantic_applicability": "not assessed; historical integrity is separate",
            "qualification": "not established by source or link validation"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path,
                        default=HERE.parent / "guest-instruction-qualification-sources.json")
    parser.add_argument("--llvm-cache", type=Path,
                        help="optional directory of the three exact fetched LLVM document files")
    parser.add_argument("--unicorn-cache", type=Path,
                        help="optional JSON array of pinned fetched UTF-8 Unicorn file responses")
    print(json.dumps(validate(parser.parse_args()), indent=2))


if __name__ == "__main__":
    main()
