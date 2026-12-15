"""On-disk views of already frozen obligations for existing coverage readers.

The journal commits to raw streams too. Require both copies on submitted media.
The extra stage fields are simulated and have to be published by the fixture.
"""
from pathlib import PurePosixPath

from origins import check, encode, sha
from pairings import NATIVE


def case_fields(work, row):
    parent = work.rows[row["identity"]["parent"]]
    ref = work.rows[parent["request"]["inputs"]["windows"]]
    config = row["identity"]["lane"].split("/")[0]
    stem = "differential/" + config + "/" + parent["identity"]["label"]
    identity = dict(reference=ref["artifacts"][0]["sha256"], stages={"reference_validation": "passed"})
    additions = {}
    branch = parent["request"]["branch"]
    if branch == "function":
        identity.update(native_target="Darwin/arm64", forge_sha256=sha(work.artifacts[NATIVE[config]+"/products/forge"]))
        for stage in ("analysis", "lifting", "native_compilation", "native_execution", "comparison"):
            identity["stages"][stage] = "passed"
        if parent["request"]["inputs"]["case"]["harness"] == "workspace":
            for variant in ("baseline", "o2"):
                prefix = stem + "/" + variant + "/workspace-"
                additions[variant] = dict(workspace_receipt_sha256=sha(work.artifacts[prefix+"lifecycle.jsonl"]),
                                          workspace_input_sha256=sha(work.artifacts[prefix+"input.bin"]),
                                          trap_outcome="signaled")
    elif branch == "excluded":
        identity["diagnostic"] = parent["request"]["inputs"]["case"]["blocked_reason"]
    return {stem+"/coverage-fields.json": encode(dict(shared=identity, additions=additions))+b"\n"}


def views(work):
    result = {}
    seen = set(work.artifacts)
    for rid, row in work.rows.items():
        key = row["identity"]
        kind = key["kind"]
        if kind == "case-result":
            files = case_fields(work, row)
        elif (kind in ("differential-call", "negative-call") and key["label"] in ("execute", "workspace-main")
              and not row["request"]["transient"]):
            build = work.rows[row["request"]["inputs"]["consumes"]["build"]]
            product, = [a["path"] for a in build["artifacts"] if "/native/bin/" in a["path"]]
            variant = PurePosixPath(product).parents[2]
            check(variant.name == key["variant"], rid)
            files = {str(variant / (name+".bin")): bytes.fromhex(row["expect"][name])
                     for name in ("stdout", "stderr")}
        else:
            continue
        check(not seen.intersection(files), rid)
        seen.update(files)
        result[rid] = files
    return result
