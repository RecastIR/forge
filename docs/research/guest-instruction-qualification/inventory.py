"""Validate the CPU.3a bounded source inventory against committed Forge history.

This does not decode instructions or determine semantic qualification. The
production C++ selectors remain authoritative. Exact source identities make a
changed selector require a renewed audit instead of silently reusing this one.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
from evidence_revisions import History, Observation, compare, sha256


def unique_keys(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f"duplicate JSON key: {key}")
        value[key] = item
    return value


def validate(path, target):
    data = json.loads(path.read_text(), object_pairs_hook=unique_keys)
    history = History(ROOT)
    baseline = history.commit(data["baseline"])
    files = {}
    for identity in data["source_identities"]:
        name = identity["path"]
        if name in files:
            raise ValueError(f"duplicate source identity: {name}")
        raw = history.read(baseline, name)
        actual = {"sha256": sha256(raw), "bytes": len(raw),
                  "lines": len(raw.splitlines()),
                  "git_blob": history.object_id(baseline, name)}
        if actual != {key: identity[key] for key in actual}:
            raise ValueError(f"source identity mismatch: {name}")
        files[name] = identity["sha256"]

    cases = json.loads(history.read(baseline, "tests/differential/cases.json"),
                      object_pairs_hook=unique_keys)
    enabled = {case["fixture_id"] for case in cases if "blocked_reason" not in case}
    ids = set()
    for category in data["categories"]:
        name = category["id"]
        if name in ids:
            raise ValueError(f"duplicate category: {name}")
        ids.add(name)
        if category["admission_status"] != "restricted":
            raise ValueError(f"category requires source-limited admission: {name}")
        if category["qualification_status"] != "unknown":
            raise ValueError(f"whole-category promotion requires a new evidence audit: {name}")
        if not category["selector"] or not category["sources"] or not category["restrictions"]:
            raise ValueError(f"incomplete source category: {name}")
        for restriction in category["restrictions"]:
            if restriction not in data["restrictions"]:
                raise ValueError(f"unknown restriction {restriction} for {name}")
        for source in category["sources"] + category["test_sources"]:
            if source not in files:
                raise ValueError(f"unpinned source {source} for {name}")
        for fixture in category["enabled_fixture_ids"]:
            if fixture not in enabled:
                raise ValueError(f"fixture {fixture} is not enabled at the baseline")

    if data["category_count"] != len(ids) or data["complete_encoding_denominator"] is not False:
        raise ValueError("invalid bounded category accounting")
    qualified = sum(row["qualification_status"] == "qualified" for row in data["categories"])
    if data["qualified_categories"] != qualified:
        raise ValueError("qualification count disagrees with category states")
    if not data["unknown_remainder"]:
        raise ValueError("unknown denominator remainder must stay explicit")

    applicability = compare(history, Observation("CPU.3a support inventory", baseline, files),
                            target)
    if applicability["status"] != "unchanged":
        raise ValueError(f"source audit is not established at target: {applicability}")
    return {"baseline": baseline, "source_files_verified": len(files),
            "source_categories": len(ids), "encoding_denominator": "unknown",
            "qualification_statuses": dict(Counter(row["qualification_status"]
                                                   for row in data["categories"])),
            "source_applicability": applicability["status"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=HERE / "support-inventory.json")
    parser.add_argument("--target", default="HEAD",
                        help="source applicability target; source equality is not qualification")
    args = parser.parse_args()
    print(json.dumps(validate(args.inventory, args.target), indent=2))


if __name__ == "__main__":
    main()
