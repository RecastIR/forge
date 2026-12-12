"""Offline, disposable parser overlays. Run under CPython 3.12 with C and M set."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import tracemalloc
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from inputs import cases, C, current
from stage import stage, replace

sys.path.insert(0, str(current.HERE.parent / "junit-reader"))
import validate
from reference_facts import elementtree_facts

VARIANTS = ("original", "stdlib", "xmltext", "helium")


def run(*args, cwd=HERE, env=None):
    return subprocess.check_output(args, cwd=cwd, env=env, timeout=180)


def store(name, data):
    (HERE / name).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def build(base, variant):
    path = base / variant
    stage(C, path, variant)
    shutil.copy(HERE / "testdata" / "profile_test.go", path)
    # Existing tests compare the exact V1 projection, which excludes Out and Err.
    # TestStreams covers the internal extension independently.
    tests = path / "parse_test.go"
    replace(tests, "if problem != nil || !reflect.DeepEqual(got, want)",
            "for i := range got {got[i].Out=nil; got[i].Err=nil}\n"
            "if problem != nil || !reflect.DeepEqual(got, want)")
    replace(tests, "value := report{schemaVersion, cases}",
            "for i := range cases {cases[i].Out=nil; cases[i].Err=nil}\n"
            "value := report{schemaVersion, cases}")
    run("go", "build", "-mod=readonly", "-buildvcs=false", "-o", "reader", ".", cwd=path)
    run("go", "test", "-mod=readonly", "-buildvcs=false", "-c", "-o", "sample", ".", cwd=path)
    print(variant, flush=True)
    print(run("./sample", cwd=path).decode(), flush=True)
    return path


def inputs(temp):
    prepared = list(cases(temp))
    current.same(len(prepared), 54)
    reports = {}
    for row, path in prepared:
        preset, key = row["preset"], row["case"]
        if key == "original" or key == "mandatory_failure" and preset == "dev":
            reports[preset if key == "original" else "failed"] = path
    damaged = temp / "malformed.xml"
    damaged.write_bytes(reports["dev"].read_bytes() + b"<")
    reports["malformed"] = damaged
    return prepared, reports


def test(path, prepared):
    reader = path / "reader"
    results = validate.compare_all(reader)
    for _, report in prepared:
        found, error = validate.candidate(reader, report)
        validate.assert_equal(error, None)
        validate.assert_equal(found, elementtree_facts(ET.parse(report)))
    return dict(current=len(prepared), **{k: len(v) for k, v in results.items() if isinstance(v, list)})


def sample(go_dir, role, path, profile=False):
    env = dict(os.environ, REPORT=str(path), BAD="1" if role == "malformed" else "",
               FAIL="1" if role=="failed" else "", SUITE=role, PHASE="facts" if profile else "")
    cmd = ["./sample", "-test.run=TestSample"]
    if profile:
        cmd += ["-test.cpuprofile=cpu", "-test.memprofile=mem"]
    output = run(*cmd, cwd=go_dir, env=env).splitlines()
    current.same(output[-1], b"PASS")
    return json.loads(output[0])


def profile(path, role, report):
    sample(path, role, report, profile=True)
    return {name: run("go", "tool", "pprof", "-top", "-nodecount=20", option,
                     "sample", name, cwd=path).decode().splitlines()
            for name, option in (("cpu", "-cum"), ("mem", "-alloc_space"))}


def python_sample(role, path):
    raw = path.read_bytes()

    def facts():
        try:
            tree = ET.fromstring(raw)
            result = elementtree_facts(tree)
            for item, entry in zip(tree.findall(".//testcase"), result["cases"], strict=True):
                for key in ("system-out", "system-err"):
                    entry[key] = [stream.text or "" for stream in item.findall(key)]
        except ET.ParseError:
            if role != "malformed":
                raise
            return
        if role == "malformed":
            raise ValueError("accepted damaged XML")
        return result

    facts()
    n = 7 if len(raw) >= 50000 else 100
    samples = []
    for _ in range(5):
        cpu = time.process_time_ns()
        start = time.perf_counter_ns()
        for _ in range(n):
            facts()
        samples.append([n, time.perf_counter_ns() - start, time.process_time_ns() - cpu])
    tracemalloc.start()
    value = facts()  # Hold the projection until after the snapshot.
    _, peak = tracemalloc.get_traced_memory()
    count = sum(stat.count for stat in tracemalloc.take_snapshot().statistics("filename"))
    tracemalloc.stop()
    del value
    return dict(facts=samples, traced_peak=peak, live_blocks=count)


def check(base):
    variants = {k: build(base, k) for k in VARIANTS}
    prepared, reports = inputs(base)
    data = {}
    for key, directory in variants.items():
        data[key] = test(directory, prepared)
        print(key, data[key], flush=True)
        store("checks.json", data)
    return variants, reports


def performance(variants, reports):
    from inputs import bench
    data = {}
    for role, report in reports.items():
        raw = report.read_bytes()
        result = data[role] = dict(sha256=sha256(raw).hexdigest(), size=len(raw))
        result["python"] = python_sample(role, report)
        for variant, directory in variants.items():
            result[variant] = sample(directory, role, report)
        script = validate.HERE / "reference_facts.py"
        for name, prefix in (("python", [sys.executable, "-B", script]),
                             *((k, [v / "reader"]) for k, v in variants.items())):
            fail = (1 if name == "python" else 4) if role == "malformed" else 0
            result[name]["rss"] = [bench.invoke(prefix + [report], C, expected=fail)[0]["rss"] for _ in range(5)]
        print(role, len(raw), flush=True)
        store("samples.json", data)
    rss(variants, reports)
    store("profiles.json", {k: profile(v, "dev", reports["dev"]) for k, v in variants.items()})


def rss(variants, reports):
    helper = next(iter(variants.values())).parent / "rss"
    run("go", "build", "-mod=readonly", "-o", helper, "rss.go")
    limits = {}
    for role, report in reports.items():
        script = validate.HERE / "reference_facts.py"
        limits[role] = result = {}
        for name, prefix in (("python", [sys.executable, "-B", script]),
                             *((k, [v / "reader"]) for k, v in variants.items())):
            fail = (1 if name == "python" else 4) if role == "malformed" else 0
            result[name] = [int(run(helper, str(fail), *prefix, report)) for _ in range(5)]
    store("rss-kib.json", limits)


if __name__ == "__main__":
    current.same(sys.version_info[:2], (3, 12))
    current.same(run("go", "env", "GOVERSION").strip(), b"go1.27.4")
    store("screen.json", json.loads(run("go", "run", "-mod=readonly", "screen.go")))
    with tempfile.TemporaryDirectory() as root:
        performance(*check(Path(root)))
