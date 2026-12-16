"""Compare all deterministic bytes after two exercises and a relocated replay."""
from contextlib import ExitStack
from collections import Counter
import json
import os

from claims import REPORTS
from origins import MIB, check, encode, sha
from records import write
from schedule import PROFILES
from strict import bundle, parse


SHARED = {"history.json", "verdict.json", *(profile+".json" for profile in PROFILES)}
SHARED.update({"watchdog.json", "watchdog/observed.zip", "watchdog/file-sizes.json", "watchdog/handoff.jsonl.gz"})
SHARED.update(profile+"/"+name for profile in PROFILES for name in (
    "expected.jsonl.gz", "observed.zip", "handoff.jsonl.gz", "file-sizes.json", "index.json", "scope.json"))
SHARED.update(profile+"/"+name for profile in ("parent", "jump") for name in REPORTS[:2])
EXERCISE = {"controls.jsonl", "omission.json", "samples.jsonl"}


def metadata(path, phase, binding):
    with bundle(path) as root:
        resource = json.loads(root.read("resources.json", phase, MIB))
        environment = json.loads(root.read("environment.json", phase, MIB))
        raw = root.read("index.json", phase, MIB)
    check(resource["complete"] is True and resource["name"] == phase, phase)
    check(all(environment[key] == expected for key, expected in binding.items()), phase+" binding")
    check(raw.endswith(b"\n"), "index line")
    index = parse(raw[:-1], "index")
    names = SHARED if phase == "replay" else SHARED | EXERCISE
    if phase == "recheck":
        names = {"controls.jsonl", "samples.jsonl"}
    check(index.keys() == names, phase+" inventory")
    return index, sha(raw)


def campaign(raw, cases):
    expected = {case["id"]: case for case in cases}
    counts = Counter()
    for line in raw.splitlines():
        actual = parse(line, "control")
        case = expected.pop(actual["id"])
        check(all(case[k] == actual["first"][k] for k in ("occurrence", "rule")), case["id"])
        check(actual["profile"] == case["profile"] and actual["intact"] != actual["rejected"], case["id"])
        counts[actual["id"].split(".")[0]] += 1
    check(not expected, "unexercised controls")
    return dict(counts)


def compare(guard, binding, paths, cases):
    phases = ("exercise", "exercise", "replay", "recheck")
    inputs = [metadata(path, phase, binding) for path, phase in zip(paths, phases, strict=True)]
    indexes, digests = zip(*inputs)
    counters = {}
    with ExitStack() as stack:
        roots = [stack.enter_context(bundle(path/"records")) for path in paths]
        ids = [os.fstat(root.fd) for root in roots]
        check(len({(st.st_dev, st.st_ino) for st in ids}) == 4, "require four distinct roots")
        for name in sorted(SHARED | EXERCISE):
            copies = 3 if name in SHARED else 2
            first = roots[0].read(name, name, 32*MIB)
            stamp = dict(size=len(first), sha256=sha(first))
            for pos in range(copies):
                check(encode(indexes[pos][name]) == encode(stamp), "digest "+name)
                if pos:
                    check(roots[pos].read(name, name, 32*MIB) == first, "different bytes "+name)
            if name == "controls.jsonl":
                counters = campaign(first, cases)
            if name in indexes[3]:
                subset = b"".join(line for line in first.splitlines(keepends=True)
                                  if json.loads(line)["id"].startswith("C12."))
                check(subset and roots[3].read(name, name) == subset, "relocated C12 differences")
                check(indexes[3][name] == dict(size=len(subset), sha256=sha(subset)), name)
            if name == "verdict.json":
                verdict = parse(first.removesuffix(b"\n"), name)
                check(all(verdict[k] == v for k, v in binding.items()), "verdict revision")
                check(all(p["accepted"] and not p["claim_clearance"] and p["qualification"] == "denied"
                          for p in verdict["profiles"].values()), "unexpected verdict")
                history = verdict["profiles"]["history"]
                check(history["semantic"] == "failed" and history["settlement"] == "UNCONFIRMED",
                      "historical disposition")
        for root in roots:
            root.finish()
    check(digests[0] == digests[1], "changed indexes")
    outcome = dict(binding, verdict=indexes[0]["verdict.json"], exercise_files=len(indexes[0]),
                   replay_files=len(indexes[2]), index_sha256=list(digests), identical_bytes=True,
                   order=list(phases), controls=counters, repeated_after_relocation=counters["C12"])
    write(guard.root/"comparison.json", outcome)
    print(encode(outcome).decode())
    return 0
