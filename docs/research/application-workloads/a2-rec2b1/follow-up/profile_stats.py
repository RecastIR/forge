"""Summarize diagnostic timing and process progress without changing observations."""
from collections import Counter
import gzip
from hashlib import sha256
import json
import re
from pathlib import Path
import sys
from xml.etree import ElementTree


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def group(name):
    if name in ("forge lift", "executable_contract", "forge inspect", "llc", "xcrun"):
        return name
    if name.startswith("opt "):
        return "opt"
    if name in ("llvm-mc", "llvm-dlltool", "lld-link", "clang"):
        return "preparation"
    if name in ("guest program", "translated", "baseline.native", "baseline.o2.native") or name.startswith("dynamic-tls-"):
        return "native"
    return "other"


def commands(data, saved=None):
    counts, seconds = Counter(), Counter()
    for c in data:
        if c["kind"] != "command":
            continue
        if saved is not None and c["case"].endswith(".test_saved_import_dispatch") != saved:
            continue
        key = group(c["name"])
        counts[key] += 1
        seconds[key] += c["seconds"]
    return {k: [n, round(seconds[k], 6)] for k, n in sorted(counts.items())}


def profile(root, name, build):
    journal = root / (name + ".xml")
    driver = root / (name + ".profile.json")
    data = json.loads(driver.read_bytes())
    rows = data["commands"]
    times = {test.get("name"): float(test.get("time"))
             for test in ElementTree.parse(journal).findall(".//testcase")}
    if len(times) != 2 or any(test.get("status") != "run" or any(test.find(tag) is not None
           for tag in ("failure", "skipped", "error")) for test in ElementTree.parse(journal).findall(".//testcase")):
        raise ValueError(name)
    generator, = (root / name).glob("generate.py-*.jsonl")
    observations = [json.loads(l) for l in generator.read_text().splitlines()]
    sums = {}
    for key in ("reviewed", "corrected"):
        for label in ("all", "saved"):
            items = [g for g in data["groups"] if label == "all" or g["case"] == "test_saved_import_dispatch"]
            valid = [g for g in items if g[key][1] is not None]
            sums[key + "_" + label] = dict(captured=sum(g["count"] for g in items),
                                           timed=sum(g["count"] for g in valid), distinct=len(items),
                                           wall_s=round(sum(g["count"]*g[key][1] for g in valid), 6),
                                           cpu_s=round(sum(g["count"]*g[key][2] for g in valid), 6))
    tools = ("forge", "tests/executable_contract", "tests/invalid_artifact", "libforge_runtime.a",
             "libforge_startup.a", "libforge_core.a")
    return dict(junit=digest(journal), tools={path: digest(build / path) for path in tools},
                replay=digest(driver), ctest_s=times, generator=commands(observations),
                totals=commands(rows), saved=commands(rows, True), existing=commands(rows, False),
                saved_s=sum(r["seconds"] for r in rows if r["kind"] == "test"
                            and r["case"].endswith(".test_saved_import_dispatch")),
                recovery=sums)


def progress(path):
    pending, totals, count = {}, Counter(), Counter()
    for line in path.read_text().splitlines():
        _, t, kind, *args = json.loads(line.removeprefix("process progress "))
        if kind == "launch":
            pending[args[0]] = (t, args[1])
        elif kind == "returned":
            start, key = pending.pop(args[0])
            totals[key] += t - start
            count[key] += 1
    return dict(sha256=digest(path), pending=pending, last_us=t,
                completed={k: [count[k], v/1e6] for k, v in totals.items()})


def capture(root, reviewed):
    builds = dict(reviewed=reviewed, corrected=root/"focus/sanitize", console=root/"focus/dev")
    records = {name: profile(root, name, build) for name, build in builds.items()}
    for name in builds:
        # Keep every profiler event, including subtests and generator commands.
        with gzip.GzipFile(root/(name + ".jsonl.gz"), "wb", mtime=0) as out:
            for path in sorted((root / name).glob("*.jsonl")):
                raw = re.sub(rb"/private/var/folders/[^/]+/[^/]+/T/", b"$TMPDIR/", path.read_bytes())
                raw = raw.replace(str(builds[name]).encode(), b"$BUILD")
                out.write(re.sub(rb"/Users/[^']+/build/tools/", b"$TOOLS/", raw))
        src = root/(name + ".profile.json")
        with gzip.GzipFile(root/(src.name + ".gz"), "wb", mtime=0) as out:
            out.write(src.read_bytes())
    return records


if __name__ == "__main__":
    if sys.argv[1] == "progress":
        print(json.dumps({s: progress(Path(s)) for s in sys.argv[2:]}, indent=2))
    else:
        print(json.dumps(capture(*map(Path, sys.argv[1:])), indent=2))
