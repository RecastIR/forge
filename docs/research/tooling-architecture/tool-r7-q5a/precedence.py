"""Add the missing cross-lane completion edges to the verified process projection."""
from collections import Counter
import json
import re

from origins import HERE, check, encode
import process_detail


def stage_ids(work, folder):
    if work.name == "witness":
        return {}
    script = (folder / "parent/.github/workflows/ci.yml").read_text().split("\njobs:\n")[1]
    jobs = re.split(r"^  ([a-z0-9-]+):\n", script, flags=re.M)[1:]
    result = {}
    for job, block in zip(jobs[::2], jobs[1::2], strict=True):
        definition = work.rows["workflow/"+job+"#0"]["request"]["inputs"]["definition"]
        fields = re.findall(r"^ +(- )?id: (\S+)$", block, flags=re.M)
        check([name for inline, name in fields if not inline] == definition["stages"], job)
        ordered = [name for _, name in fields]
        check(len(set(ordered)) == len(ordered), job+" stage ids")
        result[job] = ordered
    check(len(result) == 16, "workflow jobs")
    return result


def dependencies(work, jobs):
    """A published shared product does not imply its driver closed successfully."""
    endings = {}
    packages = []
    for rid, row in work.rows.items():
        key = row["identity"]
        if key["kind"] == "complete":
            endings[key["lane"]] = rid
        elif key["kind"] == "package":
            check(key["lane"] == "workflow/macos-dev", rid)
            packages.append(rid)

    for rid, row in work.rows.items():
        key = row["identity"]
        if key["kind"] == "driver":
            inputs = row["request"]["inputs"]
            fixtures = inputs["fixture"]
            properties = inputs["properties"]
            names = properties.get("FIXTURES_REQUIRED", [])
            for source, name in zip(fixtures, names, strict=True):
                shared = work.rows[source]["identity"]
                check(shared["kind"] == "shared" and shared["label"] == name, rid)
                setup = work.rows[shared["lane"]+"#0"]["request"]["inputs"]["properties"]
                check(setup["FIXTURES_SETUP"] == [name], source)
                yield rid, endings[shared["lane"]]

    if work.name == "witness":
        check(not packages, "unexpected workflow in witness")
        return
    # Both reference lanes belong inside the producer that publishes their results.
    job = "workflow/windows-fixtures#0"
    check(work.rows[job]["identity"]["kind"] == "job", job)
    for config in ("debug", "release"):
        lane = config+"/windows"
        check(work.lanes[lane]["producer"] == work.lanes["workflow/windows-fixtures"]["producer"], lane)
        yield lane+"#0", job

    # At this pin, the Dev packaging steps precede differential_inputs and release.
    stages = jobs["macos-dev"]
    check(stages.index("capture") < stages.index("native") < stages.index("executables") <
          stages.index("lifecycle") < stages.index("differential_inputs") <
          stages.index("release") < stages.index("negative"), "Dev stage dependencies")
    check(len(packages) == (5 if work.subject == "parent" else 2), "Dev packages")
    yield "release/inputs#0", packages[-1]


def join(work, edges):
    """Preserve the previous order within every lane. Bring forward only missing prerequisites."""
    rows = {}
    pending = set()

    def include(rid):
        if rid in rows:
            return
        check(rid not in pending, "cyclic dependency at "+rid)
        pending.add(rid)
        row = work.rows[rid]
        request = row["request"]
        if rid in edges:
            check(edges[rid] not in request["after"], rid)
            request = dict(request, after=[*request["after"], edges[rid]])
            row = dict(row, request=request)
        for parent in request["after"]:
            include(parent)
        pending.remove(rid)
        rows[rid] = row

    for rid in work.rows:
        include(rid)
    check(work.rows.keys() == rows.keys() and edges.keys() <= rows.keys(), "handoff population")
    for rid, parent in edges.items():
        row = rows[rid]
        request = row["request"]
        restored = dict(request, after=request["after"][:-1])
        check(request["after"][-1] == parent and encode(dict(row, request=restored)) == encode(work.rows[rid]), rid)
    work.rows = rows


def extend(work, folder):
    previous = work.index()["commitment"]
    jobs = stage_ids(work, folder)
    edges = dict(dependencies(work, jobs))
    join(work, edges)
    counts = Counter(work.rows[parent]["identity"]["lane"] for parent in edges.values())
    work.tallies["precedence"] = dict(previous=previous, edges=edges, producers=dict(counts), stages=jobs)
    return work


def summary(work):
    return dict(commitment=work.index()["commitment"], **work.tallies["precedence"])


def frozen(folder, catalogue, profile):
    work = extend(process_detail.frozen(folder, catalogue, profile), folder)
    doc = json.loads((HERE/"precedence.json").read_bytes())
    check(encode(summary(work)) == encode(doc["profiles"][profile]), "precedence "+profile)
    return work
