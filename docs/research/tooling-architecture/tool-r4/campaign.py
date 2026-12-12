"""Fresh Darwin campaign. Supply dedicated detached W and R3, never a developer checkout."""
import ast
from contextlib import contextmanager, redirect_stderr
import io
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import tracemalloc
from types import SimpleNamespace
from xml.etree import ElementTree as ET

from corpus import MAIN, commands, current, prepare, run

sys.path.insert(0, str(MAIN / "tools"))
import native_oracles as native

roots = {k: Path(os.environ[k]).resolve() for k in ("W", "R2", "R3")}
archive = Path(os.environ["A"]).resolve()
destination = Path(sys.argv[1]).resolve()
data = dict(host=platform.platform(), python=sys.version, archive=archive.stat().st_size,
            revisions={}, builds=[], calls={}, reports={}, warm={}, rss={})


def save():
    destination.write_text(json.dumps(data, indent=1) + "\n")


def timed(cmd, cwd, env=None):
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        start = time.perf_counter_ns()
        with subprocess.Popen(cmd, cwd=cwd, env=env, stdout=out, stderr=err) as proc:
            _, code, usage = os.wait4(proc.pid, 0)
            elapsed = time.perf_counter_ns() - start
            proc.returncode = os.waitstatus_to_exitcode(code)
        err.seek(0)
        out.seek(0)
        return (dict(ns=elapsed, rss=usage.ru_maxrss, user=usage.ru_utime, system=usage.ru_stime),
                (proc.returncode, out.read(), err.read()))


def stage(entry, cwd, op, *args):
    env = os.environ | {"FORGE_SEALED_TIMINGS": "1"} if op == "establish" else os.environ
    sample, (code, out, err) = timed([entry, op, *args], cwd, env)
    if code:
        raise RuntimeError((op, code, err))
    sample["phases"] = {line.split()[1]: int(line.split()[2]) for line in err.decode().splitlines()
                        if line.startswith("sealed ")}
    return sample, out.decode().split()


def size(tree):
    return sum(p.stat().st_size for p in tree.rglob("*") if p.is_file())


@contextmanager
def job(label, tmp):
    root = roots[label]
    revision = data["revisions"][label]
    with tempfile.TemporaryDirectory(dir=tmp) as storage:
        entry = Path(storage) / "entry"
        entry.write_bytes(subprocess.check_output(["git", "--no-replace-objects", "show",
                                                   revision + ":tools/sealed-ctest.sh"], cwd=root))
        entry.chmod(0o500)
        boot, (path, owner) = stage(entry, root, "bootstrap", revision, archive)
        directory = Path(path)
        assert directory.parent == Path("/private/tmp") and directory.name.startswith("forge-ctest.")
        try:
            boot.update(owner=(directory / "owner").stat().st_size, installed=size(directory / "go"),
                        cache=size(directory / "cache"), job=size(directory))
            item = dict(label=label, bootstrap=boot, sessions=[])
            data["builds"].append(item)
            save()
            yield item, (entry, root, directory, owner)
        finally:
            subprocess.run(["git", "worktree", "unlock", root], cwd=root, check=True)
            assert not directory.is_symlink() and (directory / "owner").is_file()
            shutil.rmtree(directory)


@contextmanager
def session(item, setup):
    entry, root, directory, owner = setup
    sample, (sid, digest) = stage(entry, root, "establish", directory, owner)
    cap = [directory, owner, sid, digest]
    record = dict(setup=sample)
    item["sessions"].append(record)
    try:
        worker = directory / sid / "worker"
        receipt = directory / sid / "receipt"
        assert current.digest(receipt.read_bytes()) == digest
        sample.update(sha=current.digest(worker.read_bytes()), worker=worker.stat().st_size,
                      receipt=receipt.stat().st_size, cache=size(directory / "cache"))
        yield record, [entry, "run", *cap, "--"], [worker]
    finally:
        record["retire"], _ = stage(entry, root, "retire", *cap)
        save()


def build(tmp, name, root, target, test=False):
    out = tmp / name
    command = ["go", *(["test", "-c"] if test else ["build"]), "-trimpath", "-mod=vendor",
               "-buildvcs=false", "-o", out, target]
    subprocess.run(command, cwd=root / "tools", env=os.environ | {"CGO_ENABLED": "0"}, check=True)
    return out


def warm(row, path, expected, bench):
    # Keep the actual Python CLI admission body, including exception order.
    source = (MAIN / current.ORACLE).read_text()
    block = ast.parse(source).body[-1].body
    assert ast.unparse(block[0]).startswith("parser = argparse.")
    start = next(i for i, node in enumerate(block) if ast.unparse(node).startswith("required = "))
    body = ast.Module(body=block[start:], type_ignores=[])
    complete = compile(body, current.ORACLE, "exec")
    assignment, = [n for n in ast.walk(body) if isinstance(n, ast.Assign)
                   and ast.unparse(n).startswith("cases = ElementTree.parse(")]
    assignment.value = ast.Name(id="preparsed", ctx=ast.Load())
    policy = compile(ast.fix_missing_locations(body), current.ORACLE, "exec")
    preset = row["preset"]
    raw = path.read_bytes()
    dest = io.StringIO()

    def parse():
        return ET.fromstring(raw).findall(".//testcase")

    scope = vars(native).copy() | dict(preparsed=parse(), args=SimpleNamespace(
        preset=preset, report=str(path), suite="release" if preset == "release" else "native", ctest_regex=False))

    def evaluate(code):
        dest.seek(0)
        dest.truncate()
        try:
            exec(code, scope)
        except SystemExit as error:
            print(error.code, file=sys.stderr)
            return 1
        return 0

    samples = {}
    for name, op in (("Parse", parse), ("Policy", lambda: evaluate(policy)),
                     ("Complete", lambda: evaluate(complete))):
        with redirect_stderr(dest):
            status = op()
            if name != "Parse":
                assert (status, b"", dest.getvalue().encode()) == expected
            times = []
            for _ in range(5):
                cpu = time.process_time_ns()
                start_ns = time.perf_counter_ns()
                for _ in range(30):
                    op()
                times.append([30, time.perf_counter_ns() - start_ns, time.process_time_ns() - cpu])
            tracemalloc.start()
            retained = op()
            used, peak = tracemalloc.get_traced_memory()
            blocks = len(tracemalloc.take_snapshot().traces)
            tracemalloc.stop()
            samples[name] = dict(samples=times, live=used, peak=peak, live_blocks=blocks)
    env = os.environ | dict(FORGE_JUNIT_BENCH_REPORT=str(path), FORGE_INVENTORY=str(path.with_name(current.INVENTORY)),
                            FORGE_TEST_RUN_ID=run, FORGE_PRESET=preset, FORGE_EXPECTED_STATUS=str(expected[0]))
    sample, (code, out, err) = timed([bench, "-test.run=^$", "-test.bench=BenchmarkAdmission",
                                     "-test.count=3", "-test.benchtime=200ms", "-test.benchmem"],
                                    roots["W"] / "tools/internal/ctestadmission", env)
    if code:
        raise RuntimeError((out, err))
    assert out.count(b"BenchmarkAdmission/") == 9
    return dict(python=samples, go=out.decode(), go_process=sample)


def rotate(group, index):
    n = index % len(group)
    return group[n:] + group[:n]


def campaign(tmp):
    assert sys.platform == "darwin" and platform.machine() == "arm64"
    for label, root in roots.items():
        data["revisions"][label] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root).decode().strip()
    reports = {}
    for row, path in prepare(tmp):
        if row["case"] not in ("original", "truncated_stderr", "missing_sanitizer"):
            continue
        key = row["preset"] + "/" + row["case"]
        py, args = commands([], row, path)
        _, expected = timed(py, MAIN)
        assert expected == (row["python_exit"], b"", row["python_stderr"].encode())
        reports[key] = row, path, py, args, expected
        data["reports"][key] = dict(sha=current.digest(path.read_bytes()), status=expected[0])
    assert len(reports) == 6
    reader = build(tmp, "reader", roots["R2"], "./ctest-junit")
    data["reader"] = dict(sha=current.digest(reader.read_bytes()), bytes=reader.stat().st_size)
    rss = build(tmp, "rss", roots["W"], Path(__file__).resolve().parents[1] / "tool-r1/xml/rss.go")
    bench = build(tmp, "bench", roots["W"], "./internal/ctestadmission", True)

    def batch(record, protected, i):
        record["sequence"] = {}
        for key in rotate(list(reports), i):
            row, path, py, args, expected = reports[key]
            sample, got = timed(protected + args, roots["W"])
            assert got == expected, (key, got)
            record["sequence"][key] = sample

    def compare(r3, r4):
        cells = []
        for key, (row, path, py, args, expected) in reports.items():
            policy = ["--policy", "--suite", "release" if row["preset"] == "release" else "native", "--", path]
            for label, cwd, cmd, want in [
                ("python", MAIN, py, expected), ("bare", roots["W"], r4[2] + args, expected),
                ("sealed", roots["W"], r4[1] + args, expected),
                ("r2", roots["R2"], [reader, *policy], row["shadow_exit"]),
                ("r3bare", roots["R3"], r3[2] + policy, row["shadow_exit"]),
                ("r3sealed", roots["R3"], r3[1] + policy, row["shadow_exit"])]:
                cells.append((key + "/" + label, cwd, cmd, want))
        for i in range(50):
            for key, cwd, cmd, want in rotate(cells, i * 7):
                sample, got = timed(cmd, cwd)
                if isinstance(want, tuple):
                    assert got == want, (key, got)
                else:
                    assert got[0] == want, (key, got)
                data["calls"].setdefault(key, []).append(sample)
            save()
            if i % 10 == 0:
                print("round", i+1, flush=True)
        for key, cwd, cmd, want in cells:
            code = want[0] if isinstance(want, tuple) else want
            data["rss"][key] = [int(subprocess.check_output([rss, str(code), *cmd], cwd=cwd)) for _ in range(5)]
        save()

    for i in range(5):
        print("job", i+1, flush=True)
        with job("W", tmp) as (item, setup):
            for n in range(5):
                with session(item, setup) as (record, protected, bare):
                    batch(record, protected, i+n)
        if i == 0:
            with job("R3", tmp) as (old, legacy), job("W", tmp) as (new, modern):
                with session(old, legacy) as r3, session(new, modern) as r4:
                    compare(r3, r4)
    assert len({s["setup"]["sha"] for b in data["builds"] if b["label"] == "W" for s in b["sessions"]}) == 1
    for key, (row, path, py, args, expected) in reports.items():
        data["warm"][key] = warm(row, path, expected, bench)
        save()
        print("warm", key, flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        campaign(Path(directory).resolve())
