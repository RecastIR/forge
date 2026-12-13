"""Replay the existing Python readers against PR #129, without launching native code."""
import ast
from collections import Counter
import csv
import gzip
import hashlib
import itertools
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
MAIN = "827e96d753a96bbbc25a75735c802431c7b38947"
APP = "7f29434e5780cad7e36ef69deb12dcde00f3ceba"
F1 = "fd30bef63792dcf47bac99bc71c45b9edc634d2d"
REVIEW = "3e6105148dd437e97d2b4304b1b361899e0b2557"
PUBLICATION = "729656860676ddc6c75814702d81cbc95a3cef77"
DRIVER = "tests/integration/test_executable.py"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args])


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def identity(root, revision):
    return git(root, "rev-parse", revision + "^{tree}").decode().strip()


def methods(source):
    text = source.decode()
    lines = text.splitlines(keepends=True)
    records = {}
    for cls in ast.parse(source).body:
        if not isinstance(cls, ast.ClassDef) or cls.name not in ("Native", "Console", "EntryLifecycle"):
            continue
        for fn in cls.body:
            if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_"):
                name = cls.name + "." + fn.name
                require(name not in records, name)
                span = lines[fn.lineno-1:fn.end_lineno]
                records[name] = dict(lines=[fn.lineno, fn.end_lineno], sha256=sha("".join(span).encode()),
                                     checks=[i for i, line in enumerate(span, fn.lineno)
                                             if "self.assert" in line or "check=True" in line])
    return records


def family(name):
    cls, method = name.split(".test_")
    if cls == "EntryLifecycle":
        return "entry"
    if cls == "Console":
        if method.startswith(("crt_", "legacy_", "math_", "embedded_", "vfprintf_")):
            return "CRT"
        if method.startswith(("forward", "bounded", "cursor", "persistent", "call_", "branch_", "tail_", "import_", "counted")):
            return "control"
        return "console-IO-and-services"
    if method == "saved_import_dispatch":
        return "saved"
    if method.startswith(("initializer", "termination", "nonnull", "null_", "startup", "finite_", "repeated_", "installed_", "top_level")):
        return "lifecycle"
    if method.startswith(("publication", "archive", "cli_", "detached_", "compiled_", "full_process")):
        return "publication"
    return "execution"


def profile(folder, label, inventory, stats):
    raw = folder / (label + ".jsonl.gz")
    with gzip.open(raw) as stream:
        events = [r for r in map(json.loads, stream) if r["script"] == "test_executable.py"]
    meta = read(folder / "attribution.json")[label]
    require(sha(gzip.decompress((folder / (label + ".profile.json.gz")).read_bytes())) == meta["replay"], label)
    names = [e["case"].removeprefix("__main__.") for e in events if e["kind"] == "test"]
    console = label == "console"
    classes = ["Console"] if console else ["Native", "EntryLifecycle"]
    wanted = [n for c in classes for n in sorted(inventory) if n.startswith(c + ".")]
    require(wanted == names, "discovery or order")
    data = {}
    for name in names:
        rows = [r for r in events if r["case"] == "__main__." + name]
        test, = [r for r in rows if r["kind"] == "test"]
        # The older observer recorded only the innermost active subtest at command time.
        commands = [[r["name"], r["exit"], r["subtest"], r.get("input_hash"), r.get("base"),
                     round(r["seconds"] * 1e6)] for r in rows if r["kind"] == "command"]
        subs = [r["subtest"] for r in rows if r["kind"] == "subtest"]
        data[name] = dict(family=family(name), seconds=test["seconds"], subtests=subs,
                          commands=commands, totals=stats.commands(rows))
    count = sum(len(r["subtests"]) for r in data.values())
    require(count == (359 if console else 250), "subtest count")
    require(stats.commands(events) == meta["totals"], "command totals")
    seconds = next(v for k, v in meta["ctest_s"].items() if k != "fixtures")
    native = [r["seconds"] for r in events if r["kind"] == "command" and stats.group(r["name"]) == "native"]
    require(len(native) == (392 if console else 259), "native commands")
    result = dict(trace_sha256=sha(raw.read_bytes()), producer=REVIEW if label == "reviewed" else F1,
                  junit_sha256=meta["junit"], tools=meta["tools"], seconds=seconds, fixture=meta["ctest_s"]["fixtures"],
                  totals=meta["totals"], subtests=count, methods=data)
    # Classify by command order, never by latency. A successful tool call alone
    # cannot prove that the following program is the file it published.
    buckets = {}
    for method in data.values():
        previous = None
        for cmd, status, *_, micros in method["commands"]:
            if stats.group(cmd) == "native":
                require(previous is not None, "unclassified launch")
                buckets.setdefault(previous, []).append(micros)
                previous = "subsequent"
            elif status == 0 and cmd in ("forge lift", "executable_contract", "xcrun"):
                previous = cmd
    later = buckets["subsequent"]
    first = list(itertools.chain.from_iterable(v for k, v in buckets.items() if k != "subsequent"))
    require(sum(first) + sum(later) == round(sum(native) * 1e6), "phase totals")
    result["by_preceding_command_us"] = {k: [len(v), sum(v), min(v), median(v), max(v)]
                                         for k, v in {**buckets, "first": first}.items()}
    if not console:
        pairs = data["Native.test_compiled_programs"]["commands"]
        pairs = [r for r in pairs if r[0] == "translated"]
        require(len(pairs) == 20 and all(a[1:3] == b[1:3] for a, b in zip(pairs[::2], pairs[1::2])), "deployed pair")
        result["deployed_medians_us"] = [median(r[-1] for r in pairs[i::2]) for i in range(2)]
        saved = data["Native.test_saved_import_dispatch"]
        require(saved["totals"] == meta["saved"] and saved["seconds"] == meta["saved_s"], "saved")
        require(Counter(c[1] for c in saved["commands"] if c[0] == "guest program") == {42: 60, 125: 4}, "dispatch")
    return result


def ci5():
    folder = ROOT / "docs/research/compilation-validation/ci5"
    output = {}
    for name, archive in (("local-results", "local-validation"), ("ordinary-48582123207", "ordinary-48582123207")):
        meta = read(folder / (name + ".json"))
        path = folder / (archive + ".zip")
        require(sha(path.read_bytes()) == meta["archive_sha256"], archive)
        expected = meta.get("raw_members_sha256")
        if expected is None:
            expected = {k + "/" + p: h for k, a in meta["artifacts"].items()
                        for p, h in a.get("retained_members_sha256", {}).items()}
        with zipfile.ZipFile(path) as z:
            require(sorted(z.namelist()) == sorted(expected), "CI.5 members")
            require(all(sha(z.read(p)) == h for p, h in expected.items()), "CI.5 bytes")
        output[name] = [meta["archive_sha256"], len(expected)]
    return output


def replay(root):
    require(identity(root, "HEAD") == identity(ROOT, APP), "application tree")
    require(git(root, "rev-parse", "HEAD").decode().strip() == APP, "application commit")
    require(not git(root, "status", "--porcelain"), "unclean application source")
    require(not git(root, "diff", "--name-only", F1, APP, "--", ".", ":!docs"), "F1 drift")
    d = root / "docs/research/application-workloads/a2-rec2b1"
    watch = d / "watchdog-investigation"
    verified = json.loads(subprocess.check_output([sys.executable, "-B", watch / "verify.py"], cwd=root))
    with (watch / "timings.csv").open() as stream:
        columns, *rows = csv.reader(stream)
    require(columns == verified["campaign"]["columns"] and len(rows) == 18, "CSV columns")
    require([r[:2] + list(map(float, r[2:])) for r in rows] == verified["campaign"].pop("milliseconds"), "CSV")
    require(verified == read(watch / "summary.json"), "1b replay")
    f = d / "follow-up"
    sys.path.insert(0, str(f))
    import profile_stats
    source = (root / DRIVER).read_bytes()
    app = methods(source)
    base = methods(git(ROOT, "show", MAIN + ":" + DRIVER))
    require(set(app) - set(base) == {"Native.test_saved_import_dispatch"} and len(base) == 100, "delta")
    changed = {k for k, v in base.items() if app[k]["sha256"] != v["sha256"]}
    require(changed == {"Native.test_import_register_loop_and_identity"}, "shared method changes")
    controls = read(f / "controls.json")
    require([len(controls[k]) for k in ("originals", "crt_successors", "additional")] == [31, 3, 18], "controls")
    require(len(read(f / "omissions.json")["results"]) == 13, "omissions")
    return dict(trees={k: identity(ROOT, k) for k in (MAIN, REVIEW, F1, PUBLICATION, APP)}, ci5=ci5(),
                one_b=sha((watch / "summary.json").read_bytes()), controls=sha((f / "controls.json").read_bytes()),
                omissions=sha((f / "omissions.json").read_bytes()), driver_sha256=sha(source), source=app, main_source=base,
                profiles={k: profile(f, k, app, profile_stats) for k in ("console", "corrected", "reviewed")})


if __name__ == "__main__":
    result = replay(Path(sys.argv[1]).resolve())
    if sys.argv[2:] == ["--emit"]:
        sys.stdout.buffer.write(gzip.compress(json.dumps(result, separators=(",", ":")).encode(), mtime=0))
    else:
        require(result == json.loads(gzip.decompress((HERE / "inventory.json.gz").read_bytes())), "inventory drift")
        print("Verified 101 method bodies, three profiles, original 1b evidence, controls and CI.5 archives.")
