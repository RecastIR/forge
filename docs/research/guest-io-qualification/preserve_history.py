#!/usr/bin/env python3
"""Verify original IO evidence and restore the archived producer in fresh history."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
START = "157c745e3676e139b99261bb7104b8304ce0cf02"
LOCAL = "24d45a344e4a854b9370bf47aac42720afa3ce8e"
PUBLISHED = "cd499a625a7c893a57c5d2d51e3e5991765d8aba"
PREFIX = HERE.relative_to(ROOT).as_posix()


def git(repository, *args, check=True, data=None):
    return subprocess.run(["git", "-C", str(repository), *args], input=data,
                          capture_output=True, check=check)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    previous = json.loads(git(ROOT, "show", START + ":" + PREFIX + "/captures.json").stdout)
    current = json.loads((HERE / "captures.json").read_text())
    by_name = {entry["name"]: entry for entry in current}
    checked = []
    for entry in previous:
        if by_name.get(entry["name"]) != entry:
            raise ValueError("original ledger entry changed: " + entry["name"])
        path = PREFIX + "/" + entry["receipt"]
        original = git(ROOT, "show", START + ":" + path).stdout
        present = (ROOT / path).read_bytes()
        if original != present or hashlib.sha256(present).hexdigest() != entry["sha256"]:
            raise ValueError("original receipt changed: " + path)
        checked.append(entry["name"])
    for name in ("local-producer.bundle", "local-producer-inventory.json"):
        path = PREFIX + "/evidence/" + name
        if git(ROOT, "show", START + ":" + path).stdout != (ROOT / path).read_bytes():
            raise ValueError("original producer archive changed: " + name)
    bundle = HERE / "evidence/local-producer.bundle"
    inventory = json.loads((HERE / "evidence/local-producer-inventory.json").read_text())
    if hashlib.sha256(bundle.read_bytes()).hexdigest() != inventory["bundle_sha256"]:
        raise ValueError("archive digest differs from original inventory")
    if bundle.stat().st_size != inventory["bundle_bytes"]:
        raise ValueError("archive byte count differs from original inventory")
    if len(inventory["objects"]) != inventory["object_count_including_delta_bases"]:
        raise ValueError("archive object inventory count differs")
    audit = json.loads((HERE / "source-audit.json").read_text())
    if audit["baseline"] != "2f27727a35f56a1d9977e38c3af7a4a58bffe594":
        raise ValueError("production source audit baseline moved")
    for item in audit["files"]:
        blob = git(ROOT, "rev-parse", audit["baseline"] + ":" + item["path"]).stdout.decode().strip()
        raw = git(ROOT, "show", audit["baseline"] + ":" + item["path"]).stdout
        if blob != item["git_blob_sha"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("audited production source identity mismatch: " + item["path"])

    temporary = ROOT / "build/tmp"
    temporary.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="io1b-history-", dir=temporary) as temporary_path:
        fresh = Path(temporary_path)
        git(fresh, "init", "--bare", ".")
        git(fresh, "fetch", "--no-tags", str(ROOT), "HEAD")
        absent = git(fresh, "cat-file", "-e", LOCAL + "^{commit}", check=False).returncode != 0
        if not absent:
            raise ValueError("archive restoration control already contains the local producer")
        git(fresh, "bundle", "verify", str(bundle))
        git(fresh, "fetch", str(bundle), "refs/heads/research/io1b-local-producer")
        local_tree = git(fresh, "rev-parse", LOCAL + "^{tree}").stdout
        if local_tree != git(fresh, "rev-parse", PUBLISHED + "^{tree}").stdout:
            raise ValueError("restored local producer tree differs from published producer")
        for item in inventory["objects"]:
            kind = git(fresh, "cat-file", "-t", item["sha"]).stdout.decode().strip()
            raw = git(fresh, "cat-file", kind, item["sha"]).stdout
            reproduced = git(fresh, "hash-object", "-t", kind, "--stdin", data=raw).stdout.decode().strip()
            if kind != item["type"] or len(raw) != item["content_bytes"] or reproduced != item["sha"]:
                raise ValueError("restored object identity mismatch: " + item["sha"])
        validation = subprocess.run(
            [sys.executable, "-B", str(HERE / "validate.py"), "historical",
             "--history", str(fresh), "--require-profiles", "--require-model-traces", "--self-check"],
            cwd=ROOT, capture_output=True, text=True, check=True)
        restored = json.loads(validation.stdout)
    report = {
        "starting_revision": START,
        "validation_revision": git(ROOT, "rev-parse", "HEAD").stdout.decode().strip(),
        "unchanged_original_receipts": checked,
        "unchanged_original_ledger_entries": len(previous),
        "unchanged_archive": {"sha256": inventory["bundle_sha256"], "bytes": inventory["bundle_bytes"]},
        "audited_production_baseline": audit["baseline"],
        "audited_production_sources": len(audit["files"]),
        "fresh_history_missing_local_producer_before_import": absent,
        "restored_producer": LOCAL,
        "restored_tree_matches": PUBLISHED,
        "verified_archive_objects": len(inventory["objects"]),
        "restored_historical_validation": {
            "command": restored["command"], "scope": restored["scope"],
            "captures": [{key: row[key] for key in
                          ("name", "status", "revision", "evidence_contract",
                           "failure_stage", "rejected_controls", "accepted_variations") if key in row}
                         for row in restored["captures"]]},
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
