"""Package byte witnesses. No restoration, replay or replacement of a historical run."""
from copy import deepcopy
import json

from campaign import check_control
from origins import HERE, check, encode, sha


def write(path, samples, case=None):
    records = json.loads((HERE / "historical.json").read_bytes())["generations"]
    views = samples.copy()
    if case:
        role = case["occurrence"]
        item = records[role]
        key = case["id"].split(".")[1]
        other = case.get("other")
        if key == "relabel":
            item["generation"] = deepcopy(records[other]["generation"])
        elif key == "mixed-trials":
            item["producer"] = deepcopy(records[other]["producer"])
        elif key in ("mixed-build", "later-success"):
            views[role] = samples[other]
        elif key == "erase-stop":
            item["expected"] = "passed"
        elif key == "acceptance-subject":
            item["subject"] = deepcopy(item["publication"])
        else:
            raise ValueError(key)
    path.mkdir(exist_ok=True)
    for role, item in records.items():
        item["sample"] = None
        if role in views:
            raw = views[role]
            item["sample"] = dict(size=len(raw), sha256=sha(raw))
            (path / (role+".json")).write_bytes(raw)
    index = encode(dict(version=1, records=records, sha256=sha(encode(records)))) + b"\n"
    (path / "history.json").write_bytes(index)
    return sha(index)


def challenge(assessment, path, samples, expected, case):
    intact = assessment.verify(path)
    check(encode(intact) == encode(expected) and intact["accepted"] and intact["semantic"] == "failed"
          and intact["settlement"] == "UNCONFIRMED" and intact["completeness"] == "incomplete", "history twin")
    digest = write(path, samples, case)
    verdict = assessment.verify(path)
    result = check_control(case, intact, verdict)
    result["submission"] = digest
    write(path, samples)
    return result
